# Copyright 2022 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo import models


class StockRule(models.Model):
    _inherit = "stock.rule"

    def _get_stock_move_values(
        self,
        product_id,
        product_qty,
        uom_id,
        location_dest_id,
        name,
        origin,
        company_id,
        values,
    ):
        res = super()._get_stock_move_values(
            product_id,
            product_qty,
            uom_id,
            location_dest_id,
            name,
            origin,
            company_id,
            values,
        )
        if values.get("rma_line_id"):
            line = self.env["rma.order.line"].browse(values["rma_line_id"])
            if line.reference_move_id:
                return res
            res["price_unit"] = line._get_price_unit()
        return res
