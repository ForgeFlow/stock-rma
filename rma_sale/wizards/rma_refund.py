# Copyright 2020 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)
from odoo import fields, models


class RmaRefund(models.TransientModel):
    _inherit = "rma.refund"

    def _prepare_item(self, line):
        res = super()._prepare_item(line)
        res["sale_line_id"] = line.sale_line_id.id
        return res

    def _convert_price_to_rma_uom(self, line, rma):
        if not line.product_uom_id or line.product_id != rma.product_id:
            return line.price_unit
        return line.product_uom_id._compute_price(line.price_unit, rma.uom_id)

    def _get_refund_price_unit(self, rma):
        price_unit = super()._get_refund_price_unit(rma)
        if rma.operation_id.refund_free_of_charge:
            return price_unit
        if rma.type == "customer":
            if rma.account_move_line_id:
                price_unit = self._convert_price_to_rma_uom(
                    rma.account_move_line_id, rma
                )
            elif rma.sale_line_id:
                price_unit = self._convert_price_to_rma_uom(rma.sale_line_id, rma)
            else:
                # Fall back to the sale price if no reference is found.
                product = rma.product_id.with_company(rma.company_id)
                price_unit = product.uom_id._compute_price(
                    product.lst_price, rma.uom_id
                )
        return price_unit

    def _get_refund_discount(self, rma):
        discount = super()._get_refund_discount(rma)
        if not rma.account_move_line_id and rma.type == "customer" and rma.sale_line_id:
            discount = rma.sale_line_id.discount
        return discount

    def _get_refund_currency(self, rma):
        currency = rma.currency_id
        if rma.type == "customer":
            if rma.account_move_line_id:
                currency = rma.account_move_line_id.currency_id
            elif rma.sale_line_id:
                currency = rma.sale_line_id.currency_id
            else:
                currency = rma.company_id.currency_id
        return currency


class RmaRefundItem(models.TransientModel):
    _inherit = "rma.refund.item"

    sale_line_id = fields.Many2one(
        comodel_name="sale.order.line", string="Sale Order Line"
    )
