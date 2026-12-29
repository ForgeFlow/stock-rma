# Copyright 2026 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo.tests import tagged

# pylint: disable=odoo-addons-relative-import
from odoo.addons.rma_account.tests.test_rma_stock_account import TestRmaStockAccount


@tagged("post_install", "-at_install")
class TestRmaPurchaseKit(TestRmaStockAccount):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if "mrp.bom" not in cls.env:
            cls.skipTest(cls, "mrp is not installed")
        cls.component = cls.product_fifo_2
        cls.kit = cls.env["product.product"].create(
            {"name": "Test Kit", "is_storable": True, "standard_price": 7}
        )
        cls.env["mrp.bom"].create(
            {
                "product_tmpl_id": cls.kit.product_tmpl_id.id,
                "type": "phantom",
                "bom_line_ids": [
                    (0, 0, {"product_id": cls.product_fifo_2.id, "product_qty": 4}),
                    (0, 0, {"product_id": cls.product_fifo_3.id, "product_qty": 1}),
                ],
            }
        )
        cls.po = cls.env["purchase.order"].create(
            {
                "partner_id": cls.partner_id.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": cls.kit.id,
                            "product_qty": 2,
                            "price_unit": 200,
                        },
                    )
                ],
            }
        )
        cls.po.button_confirm()
        cls._do_picking(cls.po.picking_ids)

    def _create_rma_line(self, product):
        return self.rma_line.new(
            {
                "type": "supplier",
                "partner_id": self.po.partner_id.id,
                "purchase_order_line_id": self.po.order_line.id,
                "product_id": product.id,
            }
        )

    def test_01_cost_kit(self):
        """
        Test the cost of a purchased kit is taken from the receipts of its components
        """
        self.assertEqual(self._create_rma_line(self.kit)._get_price_unit(), 200)
        component_values = {
            move.product_id: move.value / move.quantity
            for move in self.po.picking_ids.move_ids
        }
        self.assertEqual(len(component_values), 2)
        for product, cost in component_values.items():
            self.assertAlmostEqual(
                self._create_rma_line(product)._get_price_unit(), cost
            )
