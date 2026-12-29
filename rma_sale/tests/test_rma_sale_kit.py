# Copyright 2026 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo.tests import tagged

# pylint: disable=odoo-addons-relative-import
from odoo.addons.rma_account.tests.test_rma_stock_account import TestRmaStockAccount


@tagged("post_install", "-at_install")
class TestRmaSaleKit(TestRmaStockAccount):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if "mrp.bom" not in cls.env:
            cls.skipTest(cls, "mrp is not installed")
        cls.component_1 = cls.product_fifo_2
        cls.component_2 = cls.product_fifo_3
        cls.component_1.standard_price = 10
        cls.component_2.standard_price = 30
        cls._create_inventory(cls.component_1, 8, cls.stock_location)
        cls._create_inventory(cls.component_2, 2, cls.stock_location)
        cls.kit = cls.env["product.product"].create(
            {"name": "Test Kit", "is_storable": True}
        )
        cls.env["mrp.bom"].create(
            {
                "product_tmpl_id": cls.kit.product_tmpl_id.id,
                "type": "phantom",
                "bom_line_ids": [
                    (0, 0, {"product_id": cls.component_1.id, "product_qty": 4}),
                    (0, 0, {"product_id": cls.component_2.id, "product_qty": 1}),
                ],
            }
        )

    def test_01_cost_kit_components(self):
        """
        Test the components of a kit are received back at the cost they were
        delivered
        """
        order = self.env["sale.order"].create(
            {
                "partner_id": self.partner_id.id,
                "order_line": [
                    (0, 0, {"product_id": self.kit.id, "product_uom_qty": 2})
                ],
            }
        )
        order.action_confirm()
        self._do_picking(order.picking_ids)
        rma = self.env["rma.order"].create(
            {"partner_id": order.partner_id.id, "type": "customer"}
        )
        self.env["rma_add_sale"].with_context(
            customer=True, active_ids=rma.id, active_model="rma.order"
        ).create(
            {
                "sale_id": order.id,
                "sale_line_ids": [(6, 0, order.order_line.ids)],
            }
        ).add_lines()
        self.assertEqual(
            rma.rma_line_ids.product_id, self.component_1 | self.component_2
        )
        values = {}
        for rma_line in rma.rma_line_ids:
            rma_line.action_rma_to_approve()
            move = self._receive_rma(rma_line).move_ids
            values[move.product_id] = move.value
        self.assertEqual(values, {self.component_1: 80, self.component_2: 60})
