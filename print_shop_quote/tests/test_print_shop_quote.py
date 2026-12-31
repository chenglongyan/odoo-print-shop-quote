from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPrintShopQuote(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Print Test Customer"})
        cls.product = cls.env["product.product"].create({
            "name": "Print Test T-Shirt",
            "type": "service",
            "list_price": 20.0,
        })

    def _create_order(self, **values):
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [(0, 0, {
                "name": self.product.name,
                "product_id": self.product.id,
                "product_uom_qty": 10,
                "price_unit": 20.0,
                "tax_ids": [(6, 0, [])],
            })],
            **values,
        })
        return order

    def test_print_fields_and_deposit(self):
        order = self._create_order(print_method="dtf", print_colors=2, print_locations=3,
                                   is_rush=True, pickup_method="delivery", deposit_rate=30.0)
        self.assertEqual(order.print_stage, "draft")
        self.assertEqual(order.amount_total, 200.0)
        self.assertAlmostEqual(order.deposit_amount, 60.0)
        self.assertAlmostEqual(order.balance_amount, 140.0)

    def test_deposit_rate_boundaries(self):
        order = self._create_order(deposit_rate=100.0)
        self.assertAlmostEqual(order.deposit_amount, 200.0)
        self.assertAlmostEqual(order.balance_amount, 0.0)
        with self.assertRaises(ValidationError):
            order.deposit_rate = 120.0
        with self.assertRaises(ValidationError):
            self._create_order(deposit_rate=-1.0)

    def test_print_quantities_must_be_positive(self):
        with self.assertRaises(ValidationError):
            self._create_order(print_colors=0)
        with self.assertRaises(ValidationError):
            self._create_order(print_locations=0)

    def test_workflow_transitions(self):
        order = self._create_order()
        order.action_mark_quoted()
        self.assertEqual(order.print_stage, "quoted")
        order.action_confirm_production()
        order.action_start_production()
        order.action_finish_production()
        self.assertEqual(order.print_stage, "done")

    def test_workflow_rejects_skipped_stage(self):
        order = self._create_order()
        with self.assertRaises(UserError):
            order.action_start_production()
        self.assertEqual(order.print_stage, "draft")
        with self.assertRaises(UserError):
            order.action_finish_production()

    def test_workflow_allows_repeated_same_stage(self):
        order = self._create_order()
        order.action_mark_quoted()
        order.action_mark_quoted()
        self.assertEqual(order.print_stage, "quoted")

    def test_quotation_pdf_report_is_available(self):
        order = self._create_order(print_method="screen", print_colors=3, is_rush=True)
        html = self.env["ir.actions.report"]._render_qweb_html(
            "print_shop_quote.report_print_quote", order.ids
        )[0]
        self.assertIn(b"Print Quotation", html)
        self.assertIn(order.name.encode(), html)
        self.assertIn(b"Print Test T-Shirt", html)
        self.assertIn(b"Screen Printing", html)
