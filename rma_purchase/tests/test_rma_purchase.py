# Copyright 2017-2022 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo.fields import Datetime
from odoo.tests import common


class TestRmaPurchase(common.TransactionCase):
    def setUp(self):
        super().setUp()

        self.rma_obj = self.env["rma.order"]
        self.rma_line_obj = self.env["rma.order.line"]
        self.rma_op_obj = self.env["rma.operation"]
        self.rma_add_purchase_wiz = self.env["rma_add_purchase"]
        self.po_obj = self.env["purchase.order"]
        self.pol_obj = self.env["purchase.order.line"]
        self.product_obj = self.env["product.product"]
        self.partner_obj = self.env["res.partner"]

        self.rma_route_cust = self.env.ref("rma.route_rma_customer")

        # Create supplier
        supplier1 = self.partner_obj.create({"name": "Supplier 1"})

        # Create products
        self.product_1 = self.product_obj.create(
            {"name": "Test Product 1", "is_storable": True}
        )
        self.product_2 = self.product_obj.create(
            {"name": "Test Product 2", "is_storable": True}
        )

        # Create PO:
        self.po = self.po_obj.create(
            {
                "partner_id": supplier1.id,
            }
        )
        self.pol_1 = self.pol_obj.create(
            {
                "name": self.product_1.name,
                "order_id": self.po.id,
                "product_id": self.product_1.id,
                "product_qty": 20.0,
                "uom_id": self.product_1.uom_id.id,
                "price_unit": 100.0,
                "date_planned": Datetime.now(),
            }
        )
        self.pol_2 = self.pol_obj.create(
            {
                "name": self.product_2.name,
                "order_id": self.po.id,
                "product_id": self.product_2.id,
                "product_qty": 18.0,
                "uom_id": self.product_2.uom_id.id,
                "price_unit": 150.0,
                "date_planned": Datetime.now(),
            }
        )

        # Create RMA group:
        self.rma_group = self.rma_obj.create(
            {
                "partner_id": supplier1.id,
                "type": "supplier",
            }
        )

    def _add_purchase_line(self):
        self.rma_add_purchase_wiz.with_context(
            supplier=True, active_ids=self.rma_group.id, active_model="rma.order"
        ).create(
            {
                "purchase_id": self.po.id,
                "purchase_line_ids": [(6, 0, self.pol_1.ids)],
            }
        ).add_lines()
        return self.rma_group.rma_line_ids

    def test_01_add_from_purchase_order(self):
        """Test wizard to create supplier RMA from Purchase Orders."""
        self.assertEqual(self.rma_group.origin_po_count, 0)
        add_purchase = self.rma_add_purchase_wiz.with_context(
            supplier=True, active_ids=self.rma_group.id, active_model="rma.order"
        ).create(
            {
                "purchase_id": self.po.id,
                "purchase_line_ids": [(6, 0, self.po.order_line.ids)],
            }
        )
        add_purchase.add_lines()
        self.assertEqual(len(self.rma_group.rma_line_ids), 2)
        for t in self.rma_group.rma_line_ids.mapped("type"):
            self.assertEqual(t, "supplier")
        self.assertEqual(self.rma_group.origin_po_count, 1)

    def test_02_fill_rma_from_po_line(self):
        """Test filling a RMA (line) from a Purchase Order line."""
        rma = self.rma_line_obj.new(
            {
                "partner_id": self.po.partner_id.id,
                "purchase_order_line_id": self.pol_1.id,
                "type": "supplier",
            }
        )
        self.assertFalse(rma.product_id)
        rma._onchange_purchase_order_line_id()
        self.assertEqual(rma.product_id, self.product_1)
        self.assertEqual(rma.product_qty, 20.0)

    def test_03_purchased_qty_other_uom(self):
        """The purchased quantity is given in the unit of the RMA line."""
        rma = self._add_purchase_line()
        rma.purchase_policy = "ordered"
        self.assertEqual(rma.qty_to_purchase, 20)
        self.po.copy({"order_line": False}).write(
            {
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": self.product_1.id,
                            "product_qty": 1,
                            "uom_id": self.env.ref("uom.product_uom_dozen").id,
                            "rma_line_id": rma.id,
                        },
                    )
                ]
            }
        )
        rma.manual_purchase_line_ids.order_id.button_confirm()
        rma.invalidate_recordset()
        self.assertEqual(rma.qty_purchased, 12)
        self.assertEqual(rma.qty_to_purchase, 8)

    def test_04_create_purchase_order(self):
        """Generate a Purchase Order from a supplier RMA."""
        rma = self._add_purchase_line()
        rma.purchase_policy = "ordered"
        wizard = (
            self.env["rma.order.line.make.purchase.order"]
            .with_context(active_ids=rma.ids, active_model="rma.order.line")
            .create({})
        )
        self.assertEqual(wizard.item_ids.rma_line_id, rma)
        wizard.create_purchase_order()
        order_line = rma.manual_purchase_line_ids
        self.assertEqual(order_line.order_id.partner_id, rma.partner_id)
        self.assertEqual(order_line.product_qty, 20)
        self.assertEqual(order_line.uom_id, rma.uom_id)

    def test_05_search_line_by_product(self):
        """The purchase line can be found by its product and by its order."""
        self.pol_1.name = False
        lines = self.pol_obj.with_context(rma=True)
        for name in (self.product_1.name, self.po.name):
            found = [line_id for line_id, _name in lines.name_search(name)]
            self.assertIn(self.pol_1.id, found)
        domain = [("display_name", "not ilike", self.product_1.name)]
        self.assertNotIn(self.pol_1, lines.search(domain))
        self.assertIn(self.pol_2, lines.search(domain))
