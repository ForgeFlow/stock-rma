# Copyright 2026 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo import models


class StockMove(models.Model):
    _inherit = "stock.move"

    def _get_value_from_returns(self, quantity, at_date=None):
        rma_line = self.rma_line_id
        if (
            self.is_in
            and rma_line.type == "supplier"
            and not rma_line.reference_move_id
        ):
            price_unit = rma_line._get_purchase_price_unit(self.product_id)
            if price_unit is not None:
                return {
                    "value": price_unit * quantity,
                    "quantity": quantity,
                    "description": self.env._(
                        "Value based on the receipts of %(purchase)s",
                        purchase=rma_line.sudo().origin or rma_line.name,
                    ),
                }
        return super()._get_value_from_returns(quantity, at_date=at_date)
