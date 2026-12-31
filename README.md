# Print Shop Quote — Odoo 20 Community demo

A small, self-contained Odoo 20 addon that adds print-shop quoting, a light production workflow and a printable PDF quotation on top of Odoo Sales.

https://github.com/user-attachments/assets/aeda826f-4663-40f3-8a1a-c991a857238c

42-second captioned walkthrough · [MP4 file](docs/demo.mp4) · [Issue #1](https://github.com/chenglongyan/odoo-print-shop-quote/issues/1)

Built for small screen-printing, DTF and embroidery shops that need more than a generic Sales order but do not need a full ERP implementation.

## What it does

- **Print Quote tab on Sales Orders**
  - Printing method: Screen Printing, DTF, Embroidery or Other
  - Number of colors and print locations
  - Rush order flag and pickup method (store pickup / delivery)
  - Deposit rate with computed deposit and balance amounts
- **Print Queue** under Sales → Orders → Print Queue
  - All active print jobs in one list with stage badges, rush highlighting, totals and deposit sums
  - Opens the normal Sales order form for editing
- **Guarded production workflow**
  - Buttons on the order form: `Submit Quote` → `Confirm Production` → `Start Production` → `Finish Production`
  - Stages: Draft → Quoted → Production Confirmed → In Production → Completed
  - Invalid jumps raise a `UserError`; repeating the current stage is a safe no-op
  - Stage changes are tracked in the Odoo chatter
- **Printable PDF quotation**
  - Gear / Print menu on any Sales Order → **Print Quote**
  - QWeb PDF on the standard Odoo company layout: customer, order lines, print specification, totals, deposit/balance and approval signature line
- **CSV order importer**
  - Small standard-library-only script using Odoo 20's JSON-2 external API
  - Creates missing customers and service products, validates input row by row and creates draft quotations

## Screenshots

### Print Queue

![Print Queue](docs/screenshots/01-print-queue.png)

### Print Quote tab and chatter tracking

![Print Quote tab](docs/screenshots/02-print-quote-tab.png)

### Generated PDF quotation

![Print quotation PDF](docs/screenshots/03-print-quotation-pdf.png)

## Installation

Requirements: **Odoo 20.0 Community** with Sales (`sale_management`, installed automatically as a dependency), Python 3.12+ and PostgreSQL. PDF output uses `wkhtmltopdf` through Odoo's `base_report_wkhtmltox` module.

1. Clone the repository and add it to `addons_path` in your `odoo.conf`:

   ```ini
   addons_path = /path/to/odoo/addons,/path/to/odoo/odoo/addons,/path/to/odoo-print-shop-quote
   ```

2. Install the module:

   ```bash
   python odoo-bin -c odoo.conf -d odoo -i print_shop_quote --stop-after-init
   python odoo-bin -c odoo.conf -d odoo
   ```

   Alternatively, start Odoo and install **Print Shop Quote** from Apps (enable developer mode and update the apps list first).

3. Open **Sales → Orders → Print Queue**, or open any quotation and use the **Print Quote** tab.

### PDF on Windows

Odoo 20 Community can print PDFs with `wkhtmltopdf`. Install [wkhtmltopdf 0.12.6](https://wkhtmltopdf.org/downloads.html) and make sure `wkhtmltopdf.exe` is on the `PATH` used to start Odoo. The first PDF request after installing or updating modules can be slower because Odoo builds its report asset bundles on demand; subsequent PDFs are quick.

## Import orders from CSV

The sample file [`print_shop_quote/data/sample_orders.csv`](print_shop_quote/data/sample_orders.csv) shows the expected columns:

| Column | Example | Notes |
| --- | --- | --- |
| `customer` | Acme Coffee Roasters | Contact name |
| `email` | orders@acmecoffee.example | Used to match an existing contact or create a new one |
| `product` | Screen Printed T-Shirt | Used to match or create a service product |
| `quantity` | 48 | Positive number |
| `unit_price` | 18.00 | Price per unit |
| `print_method` | screen | `screen`, `dtf`, `embroidery` or `other` |
| `print_colors` | 3 | Integer, at least 1 |
| `print_locations` | 1 | Integer, at least 1 |
| `is_rush` | yes | `yes/no`, `true/false`, `1/0` |
| `pickup_method` | pickup | `pickup` or `delivery` |
| `deposit_rate` | 50 | Percentage between 0 and 100 |

Create an API key in Odoo under **Preferences → Security → API Keys → Create API Key**, then export it before running the script:

```bash
export ODOO_URL="http://localhost:8069"
export ODOO_DB="odoo"                        # optional unless the server hosts several databases
export ODOO_API_KEY="your-api-key"
python print_shop_quote/scripts/import_orders.py print_shop_quote/data/sample_orders.csv
```

PowerShell:

```powershell
$env:ODOO_URL="http://localhost:8069"
$env:ODOO_DB="odoo"
$env:ODOO_API_KEY="your-api-key"
python print_shop_quote/scripts/import_orders.py print_shop_quote/data/sample_orders.csv
```

Example output:

```text
Created S00023 | Acme Coffee Roasters | total 993.60 | deposit 496.80 | stage draft
Created S00024 | Harbor Run Club | total 1449.00 | deposit 579.60 | stage draft
Created S00025 | Northside Bakery | total 1092.50 | deposit 546.25 | stage draft
Created S00026 | Summit Fitness | total 1380.00 | deposit 828.00 | stage draft
Done: 4 order(s) created, 0 row(s) skipped.
```

Odoo 20's `/json/2/<model>/<method>` endpoints authenticate with `Authorization: Bearer <api_key>` and `X-odoo-database: <db>`. XML-RPC and `/jsonrpc` are marked deprecated in Odoo 19 and scheduled for removal in Odoo 22, so the importer uses the JSON-2 API. It is intentionally small: it creates missing contacts and products as service products, and does not deduplicate orders if you run it twice.

## Tests

```bash
python odoo-bin -c odoo.conf -d odoo -u print_shop_quote \
  --test-enable --test-tags /print_shop_quote --stop-after-init
```

All 7 tests pass on Odoo 20.0 Community (Windows, PostgreSQL). They cover print fields and deposit math, boundaries and constraints, workflow transitions, skipped-stage rejection, repeated-stage idempotency and QWeb report rendering.

## Project structure

```text
print_shop_quote/
├── __manifest__.py                 # Odoo 20 addon manifest (depends: sale_management)
├── models/sale_order.py            # _inherit "sale.order": fields, constraints, workflow methods
├── views/sale_order_views.xml      # Print Quote tab + workflow buttons on the order form
├── views/print_queue_views.xml     # Dedicated list view + window action
├── views/print_shop_menus.xml      # Sales → Orders → Print Queue menu
├── report/print_quote_templates.xml # QWeb PDF report template
├── report/print_quote_reports.xml  # ir.actions.report binding (Print Quote)
├── data/sample_orders.csv          # Sample import file
├── scripts/import_orders.py        # CSV importer using Odoo 20 JSON-2 API
└── tests/test_print_shop_quote.py  # 7 automated tests
```

## Design notes and limitations

- The addon extends `sale.order` with `_inherit` and XPath view inheritance; no Odoo core files are modified.
- The print workflow stage is separate from the standard Sales order state, so normal quotation, confirmation and invoicing flows still work. The workflow buttons are hidden on cancelled orders.
- Deposit amount is informational for quoting. It does not post an accounting payment or create an invoice; connecting it to a payment provider or invoice plan would be a natural next step for a client project.
- Tested with one company and USD in the demo. Multi-company, multi-currency edge cases, customer portal approvals and delivery/stock integration were intentionally left out of this small demo.

## About

I build custom Odoo addons and Odoo + n8n/AI automations for small businesses. If you need a focused customization — custom fields, workflows, QWeb reports, CSV/API imports or integrations — email **alanx.yan@gmail.com** or open an issue.

License: LGPL-3. See [LICENSE](LICENSE).
