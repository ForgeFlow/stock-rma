# Copyright (C) 2022 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo import models


class RmaMakePicking(models.TransientModel):
    _inherit = "rma_make_picking.wizard"

    def _create_picking(self):
        res = super()._create_picking()
        if self.env.context.get("picking_type") != "outgoing":
            return res
        for line in self.item_ids.line_id:
            carrier = line._get_delivery_carrier()
            if carrier:
                line._get_out_pickings().filtered(
                    lambda picking: not picking.carrier_id
                    and picking.state not in ("done", "cancel")
                ).carrier_id = carrier
        return res
