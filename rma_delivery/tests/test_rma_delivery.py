# Copyright (C) 2022 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo.addons.rma.tests.test_rma import TestRma


class TestRmaDelivery(TestRma):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product_delivery_normal = cls.env["product.product"].create(
            {
                "name": "Normal Delivery Charges",
                "type": "service",
                "list_price": 10.0,
            }
        )
        cls.carrier_id = cls.env["delivery.carrier"].create(
            {
                "name": "Test Carrier",
                "fixed_price": 10,
                "delivery_type": "fixed",
                "product_id": cls.product_delivery_normal.id,
            }
        )
        cls.rma_cust_replace_op_id.write(
            {
                "default_carrier_id": cls.carrier_id.id,
            }
        )

    def _create_transfer(self, lines, picking_type):
        self.rma_make_picking.with_context(
            active_id=lines.ids[0],
            active_ids=lines.ids,
            active_model="rma.order.line",
            picking_type=picking_type,
        ).create({})._create_picking()

    def _validate(self, picking):
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
            move.picked = True
        picking._action_done()

    def test_rma_delivery(self):
        lines = self.rma_customer_id.rma_line_ids
        lines.action_rma_to_approve()
        self._create_transfer(lines, "incoming")
        receipts = lines._get_in_pickings()
        self.assertTrue(receipts)
        self.assertFalse(receipts.carrier_id)
        self._validate(receipts)
        self._create_transfer(lines, "outgoing")
        self.assertEqual(lines._get_out_pickings().carrier_id, self.carrier_id)

    def test_done_delivery_is_not_changed(self):
        line = self.rma_customer_id.rma_line_ids[0]
        line.delivery_policy = "ordered"
        line.product_qty = 2
        line.action_rma_to_approve()
        wizard = self.rma_make_picking.with_context(
            active_id=line.id,
            active_ids=line.ids,
            active_model="rma.order.line",
            picking_type="outgoing",
        ).create({})
        wizard.item_ids.qty_to_deliver = 1
        wizard._create_picking()
        first_delivery = line._get_out_pickings()
        first_delivery.carrier_id = False
        self._validate(first_delivery)
        self.assertEqual(first_delivery.state, "done")
        self._create_transfer(line, "outgoing")
        second_delivery = line._get_out_pickings() - first_delivery
        self.assertFalse(first_delivery.carrier_id)
        self.assertEqual(second_delivery.carrier_id, self.carrier_id)
