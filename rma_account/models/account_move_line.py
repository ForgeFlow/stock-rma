# Copyright 2017-22 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo import api, fields, models
from odoo.fields import Domain


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    @api.model
    def _search_display_name(self, operator, value):
        domain = super()._search_display_name(operator, value)
        if self.env.context.get("rma"):
            domain = Domain.AND(
                [
                    domain,
                    [("display_type", "in", ("product", "line_section", "line_note"))],
                ]
            )
        return domain

    def _compute_display_name(self):
        if not self.env.context.get("rma"):
            return super()._compute_display_name()
        for inv in self:
            if inv.move_id.ref:
                name = "INV:{} | REF:{} | ORIG:{} | PART:{} | QTY:{}".format(
                    inv.move_id.name or "",
                    inv.move_id.invoice_origin or "",
                    inv.move_id.ref or "",
                    inv.product_id.name,
                    inv.quantity,
                )
                inv.display_name = name
            elif inv.move_id.name:
                name = "INV:{} | ORIG:{} | PART:{} | QTY:{}".format(
                    inv.move_id.name or "",
                    inv.move_id.invoice_origin or "",
                    inv.product_id.name,
                    inv.quantity,
                )
                inv.display_name = name

    def _compute_used_in_rma_count(self):
        for invl in self:
            rma_lines = invl.mapped("rma_line_ids")
            invl.used_in_rma_line_count = len(rma_lines)

    def _compute_rma_count(self):
        for invl in self:
            rma_lines = invl.mapped("rma_line_id")
            invl.rma_line_count = len(rma_lines)

    used_in_rma_line_count = fields.Integer(
        compute="_compute_used_in_rma_count", string="# of used RMA"
    )
    rma_line_count = fields.Integer(compute="_compute_rma_count", string="# of RMA")
    rma_line_ids = fields.One2many(
        comodel_name="rma.order.line",
        inverse_name="account_move_line_id",
        string="RMA",
        readonly=True,
        help="This will contain the RMA lines for the invoice line",
    )
    rma_line_id = fields.Many2one(
        comodel_name="rma.order.line",
        string="RMA line",
        ondelete="set null",
        index=True,
        help="This will contain the rma line that originated this line",
    )

    @api.depends("rma_line_id.move_ids.state", "rma_line_id.move_ids.value")
    def _compute_cogs_move_ids(self):
        res = super()._compute_cogs_move_ids()
        for line in self.filtered("rma_line_id"):
            moves = line.rma_line_id.move_ids.filtered(
                lambda m: (
                    m.is_valued
                    or m.is_dropship
                    or any(ml._is_consigned_valued_line() for ml in m.move_line_ids)
                )
            )
            # The cost to reverse is the one of the products returned: adding their
            # replacement would cancel it out
            returns = moves.filtered(lambda m: m.location_id.usage == "customer")
            line.cogs_move_ids |= returns or moves
        return res
