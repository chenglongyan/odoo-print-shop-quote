{
    "name": "Print Shop Quote",
    "version": "20.0.1.0.0",
    "category": "Sales/Sales",
    "summary": "Print-shop quote fields, workflow stages and PDF quotation for sale orders",
    "description": """
Adds print-shop specific quotation fields (printing method, colors, locations,
rush flag, pickup method, deposit) and a simple quote-to-production workflow on
sales orders, plus a printable PDF quotation.
    """,
    "author": "Cheng Long Yan",
    "website": "https://github.com/chenglongyan",
    "license": "LGPL-3",
    "depends": ["sale_management"],
    "data": [
        "views/sale_order_views.xml",
        "views/print_queue_views.xml",
        "views/print_shop_menus.xml",
        "report/print_quote_templates.xml",
        "report/print_quote_reports.xml",
    ],
    "installable": True,
    "application": False,
}
