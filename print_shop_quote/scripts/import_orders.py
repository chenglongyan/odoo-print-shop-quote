#!/usr/bin/env python3
"""Import print-shop orders from a CSV file into Odoo 20 via the JSON-2 API.

Environment variables:
    ODOO_URL      Base URL of the Odoo server (default: http://localhost:8069)
    ODOO_API_KEY  API key of an Odoo user allowed to create contacts and sales orders
    ODOO_DB       Database name (optional; only needed when the server hosts several databases)

Usage:
    python scripts/import_orders.py data/sample_orders.csv
"""

import argparse
import csv
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

PRINT_METHODS = {"screen", "dtf", "embroidery", "other"}
PICKUP_METHODS = {"pickup", "delivery"}
TRUTHY = {"1", "true", "yes", "y", "on"}
FALSY = {"0", "false", "no", "n", "off", ""}


class OdooClient:
    """Minimal JSON-2 API client using only the Python standard library."""

    def __init__(self, url, api_key, db=None, timeout=30):
        self.url = url.rstrip("/")
        self.api_key = api_key
        self.db = db
        self.timeout = timeout

    def call(self, model, method, payload=None):
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        if self.db:
            headers["X-odoo-database"] = self.db
        request = urllib.request.Request(
            f"{self.url}/json/2/{model}/{method}",
            data=json.dumps(payload or {}).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            try:
                error = json.loads(body)
                message = f"{error.get('name', 'Error')}: {error.get('message', body)}"
            except ValueError:
                message = body[:500]
            raise RuntimeError(f"{model}.{method} failed (HTTP {exc.code}): {message}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Cannot reach Odoo at {self.url}: {exc.reason}") from exc


def parse_bool(value, field):
    text = (value or "").strip().lower()
    if text in TRUTHY:
        return True
    if text in FALSY:
        return False
    raise ValueError(f"{field}: expected yes/no, got {value!r}")


def parse_number(value, field, number_type, minimum=None, maximum=None):
    try:
        number = number_type((value or "").strip())
    except ValueError as exc:
        raise ValueError(f"{field}: expected a number, got {value!r}") from exc
    if minimum is not None and number < minimum:
        raise ValueError(f"{field}: must be >= {minimum}, got {number}")
    if maximum is not None and number > maximum:
        raise ValueError(f"{field}: must be <= {maximum}, got {number}")
    return number


def clean_row(raw, row_number):
    """Validate one CSV row and return a normalized dictionary."""
    row = {key.strip(): (value or "").strip() for key, value in raw.items() if key}
    required = [
        "customer", "email", "product", "quantity", "unit_price",
        "print_method", "print_colors", "print_locations",
        "is_rush", "pickup_method", "deposit_rate",
    ]
    missing = [key for key in required if not row.get(key)]
    if missing:
        raise ValueError(f"row {row_number}: missing required values: {', '.join(missing)}")

    print_method = row["print_method"].lower()
    if print_method not in PRINT_METHODS:
        raise ValueError(f"print_method: expected one of {sorted(PRINT_METHODS)}, got {row['print_method']!r}")
    pickup_method = row["pickup_method"].lower()
    if pickup_method not in PICKUP_METHODS:
        raise ValueError(f"pickup_method: expected one of {sorted(PICKUP_METHODS)}, got {row['pickup_method']!r}")

    return {
        "customer": row["customer"],
        "email": row["email"],
        "product": row["product"],
        "quantity": parse_number(row["quantity"], "quantity", float, minimum=0.01),
        "unit_price": parse_number(row["unit_price"], "unit_price", float, minimum=0),
        "print_method": print_method,
        "print_colors": parse_number(row["print_colors"], "print_colors", int, minimum=1),
        "print_locations": parse_number(row["print_locations"], "print_locations", int, minimum=1),
        "is_rush": parse_bool(row["is_rush"], "is_rush"),
        "pickup_method": pickup_method,
        "deposit_rate": parse_number(row["deposit_rate"], "deposit_rate", float, minimum=0, maximum=100),
    }


def first_id(result):
    """JSON-2 create returns a list of ids; be tolerant of ints and dicts."""
    if isinstance(result, list):
        return result[0]
    if isinstance(result, dict):
        return result["id"]
    return result


def find_or_create_partner(client, name, email):
    found = client.call("res.partner", "search_read", {
        "domain": [["email", "=ilike", email]],
        "fields": ["id", "name"],
        "limit": 1,
    })
    if found:
        return found[0]["id"]
    created = client.call("res.partner", "create", {
        "vals_list": [{"name": name, "email": email}],
    })
    return first_id(created)


def find_or_create_product(client, name, unit_price):
    found = client.call("product.product", "search_read", {
        "domain": [["name", "=", name]],
        "fields": ["id"],
        "limit": 1,
    })
    if found:
        return found[0]["id"]
    created = client.call("product.product", "create", {
        "vals_list": [{"name": name, "type": "service", "list_price": unit_price}],
    })
    return first_id(created)


def import_row(client, row):
    partner_id = find_or_create_partner(client, row["customer"], row["email"])
    product_id = find_or_create_product(client, row["product"], row["unit_price"])
    order_ids = client.call("sale.order", "create", {
        "vals_list": [{
            "partner_id": partner_id,
            "print_method": row["print_method"],
            "print_colors": row["print_colors"],
            "print_locations": row["print_locations"],
            "is_rush": row["is_rush"],
            "pickup_method": row["pickup_method"],
            "deposit_rate": row["deposit_rate"],
            "order_line": [[0, 0, {
                "name": row["product"],
                "product_id": product_id,
                "product_uom_qty": row["quantity"],
                "price_unit": row["unit_price"],
            }]],
        }],
    })
    order_id = first_id(order_ids)
    return client.call("sale.order", "read", {
        "ids": [order_id],
        "fields": ["name", "amount_total", "deposit_amount", "print_stage"],
    })[0]


def main():
    default_csv = Path(__file__).resolve().parent.parent / "data" / "sample_orders.csv"
    parser = argparse.ArgumentParser(description="Import print-shop orders from CSV into Odoo 20 (JSON-2 API).")
    parser.add_argument("csv_file", nargs="?", default=str(default_csv), help="CSV file to import")
    args = parser.parse_args()

    url = os.environ.get("ODOO_URL", "http://localhost:8069")
    api_key = os.environ.get("ODOO_API_KEY")
    db = os.environ.get("ODOO_DB") or None
    if not api_key:
        parser.error("ODOO_API_KEY is not set. Create an API key in Odoo and export it first.")

    csv_path = Path(args.csv_file)
    if not csv_path.is_file():
        parser.error(f"CSV file not found: {csv_path}")

    client = OdooClient(url, api_key, db=db)
    created = 0
    failed = 0
    try:
        with csv_path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                parser.error("CSV file has no header row")
            for row_number, raw in enumerate(reader, start=2):
                try:
                    row = clean_row(raw, row_number)
                    order = import_row(client, row)
                except (ValueError, RuntimeError) as exc:
                    failed += 1
                    print(f"[row {row_number}] skipped: {exc}", file=sys.stderr)
                    continue
                created += 1
                print(
                    f"Created {order['name']} | {row['customer']} | "
                    f"total {order['amount_total']:.2f} | deposit {order['deposit_amount']:.2f} | "
                    f"stage {order['print_stage']}"
                )
    except OSError as exc:
        parser.error(f"Cannot read CSV file: {exc}")

    print(f"Done: {created} order(s) created, {failed} row(s) skipped.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
