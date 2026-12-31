from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    print_method = fields.Selection(
        selection=[
            ("screen", "Screen Printing"),
            ("dtf", "DTF"),
            ("embroidery", "Embroidery"),
            ("other", "Other"),
        ],
        string="Printing Method",
        default="screen",
        required=True,
    )
    print_colors = fields.Integer(string="Number of Colors", default=1)
    print_locations = fields.Integer(string="Print Locations", default=1)
    is_rush = fields.Boolean(string="Rush Order")
    pickup_method = fields.Selection(
        selection=[
            ("pickup", "Store Pickup"),
            ("delivery", "Delivery"),
        ],
        string="Pickup Method",
        default="pickup",
        required=True,
    )
    print_stage = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("quoted", "Quoted"),
            ("confirmed", "Production Confirmed"),
            ("in_production", "In Production"),
            ("done", "Completed"),
        ],
        string="Print Workflow Stage",
        default="draft",
        required=True,
        copy=False,
        tracking=True,
    )
    deposit_rate = fields.Float(string="Deposit Rate (%)", default=50.0)
    deposit_amount = fields.Monetary(
        string="Deposit Amount",
        compute="_compute_deposit_amount",
        currency_field="currency_id",
    )
    balance_amount = fields.Monetary(
        string="Balance Amount",
        compute="_compute_deposit_amount",
        currency_field="currency_id",
    )

    @api.depends("amount_total", "deposit_rate")
    def _compute_deposit_amount(self):
        for order in self:
            rate = max(0.0, min(order.deposit_rate, 100.0))
            order.deposit_amount = order.amount_total * rate / 100.0
            order.balance_amount = order.amount_total - order.deposit_amount

    @api.constrains("deposit_rate")
    def _check_deposit_rate(self):
        for order in self:
            if not 0.0 <= order.deposit_rate <= 100.0:
                raise ValidationError(
                    self.env._("Deposit rate must be between 0 and 100.")
                )

    @api.constrains("print_colors", "print_locations")
    def _check_print_quantities(self):
        for order in self:
            if order.print_colors < 1 or order.print_locations < 1:
                raise ValidationError(
                    self.env._("Colors and locations must be at least 1.")
                )

    def _set_print_stage(self, stage):
        self.ensure_one()
        if self.print_stage == stage:
            return
        previous_stage = {
            "quoted": "draft",
            "confirmed": "quoted",
            "in_production": "confirmed",
            "done": "in_production",
        }.get(stage)
        if previous_stage and self.print_stage != previous_stage:
            raise UserError(
                self.env._(
                    "Order %(order)s cannot move to %(stage)s from %(current)s.",
                    order=self.name,
                    stage=stage,
                    current=self.print_stage,
                )
            )
        self.write({"print_stage": stage})

    def action_mark_quoted(self):
        self._set_print_stage("quoted")
        return True

    def action_confirm_production(self):
        self._set_print_stage("confirmed")
        return True

    def action_start_production(self):
        self._set_print_stage("in_production")
        return True

    def action_finish_production(self):
        self._set_print_stage("done")
        return True
