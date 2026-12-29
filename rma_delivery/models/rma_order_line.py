# Copyright 2026 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo import models


class RmaOrderLine(models.Model):
    _inherit = "rma.order.line"

    def _get_delivery_carrier(self):
        self.ensure_one()
        return self.operation_id.default_carrier_id
