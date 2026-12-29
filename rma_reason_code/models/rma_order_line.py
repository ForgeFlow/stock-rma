# Copyright 2024 ForgeFlow S.L. (https://www.forgeflow.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class RMAOrderLine(models.Model):
    _inherit = "rma.order.line"

    reason_code_ids = fields.Many2many(
        "rma.reason.code",
        "rma_order_line_reason_code_rel",
        string="Reason Code",
        domain="[('id', 'in', allowed_reason_code_ids)]",
    )
    allowed_reason_code_ids = fields.Many2many(
        comodel_name="rma.reason.code",
        compute="_compute_allowed_reason_code_ids",
    )

    @api.depends("type")
    def _compute_allowed_reason_code_ids(self):
        for rec in self:
            codes = self.env["rma.reason.code"]
            if rec.type == "customer":
                codes = codes.search([("rma_type", "in", ["customer", "both"])])
            else:
                codes = codes.search([("rma_type", "in", ["supplier", "both"])])
            rec.allowed_reason_code_ids = codes

    @api.constrains("reason_code_ids", "type")
    def _check_reason_code_ids(self):
        for rec in self:
            reasons = rec.reason_code_ids.filtered(
                lambda reason, rec=rec: reason.rma_type not in (rec.type, "both")
            )
            if reasons:
                raise ValidationError(
                    self.env._(
                        "These reason codes are not allowed for this type of RMA "
                        "(%(type)s): %(reasons)s.",
                        type=dict(rec._fields["type"]._description_selection(self.env))[
                            rec.type
                        ],
                        reasons=", ".join(reasons.mapped("name")),
                    )
                )
