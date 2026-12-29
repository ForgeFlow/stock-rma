# Copyright 2022 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo.tests import Form

# pylint: disable=odoo-addons-relative-import
from odoo.addons.rma_account.tests.test_rma_stock_account import TestRmaStockAccount


class TestRmaStockAccountSale(TestRmaStockAccount):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.operation_receive_refund = cls.env.ref(
            "rma_account.rma_operation_customer_refund"
        )
        customer1 = cls.env["res.partner"].create({"name": "Customer 1"})
        cls.product_fifo_1.standard_price = 1234
        cls._create_inventory(cls.product_fifo_1, 20.0, cls.env.ref("rma.location_rma"))
        cls.so1 = cls.env["sale.order"].create(
            {
                "partner_id": customer1.id,
                "partner_invoice_id": customer1.id,
                "partner_shipping_id": customer1.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "name": cls.product_fifo_1.name,
                            "product_id": cls.product_fifo_1.id,
                            "product_uom_qty": 20.0,
                            "product_uom_id": cls.product_fifo_1.uom_id.id,
                            "price_unit": 800,
                        },
                    ),
                ],
            }
        )
        cls.so1.action_confirm()
        for ml in cls.so1.picking_ids.move_line_ids:
            ml.quantity = ml.quantity_product_uom
            ml.picked = True
        cls.so1.picking_ids.button_validate()

    def test_01_cost_from_so_move(self):
        """
        Test the price unit is taken from the cost of the stock move associated to
        the SO
        """
        so_line = self.so1.order_line.filtered(
            lambda r: r.product_id == self.product_fifo_1
        )
        self.product_fifo_1.standard_price = 5678  # this should not be taken
        customer_view = self.env.ref("rma_sale.view_rma_line_form")
        rma_line = Form(
            self.rma_line.with_context(customer=1).with_user(self.rma_basic_user),
            view=customer_view.id,
        )
        rma_line.partner_id = self.so1.partner_id
        rma_line.sale_line_id = so_line
        rma_line.price_unit = 4356
        rma_line = rma_line.save()
        rma_line.action_rma_to_approve()
        picking = self._receive_rma(rma_line)
        # The price is not the standard price, is the value of the outgoing move
        # of the SO
        self.assertEqual(picking.move_ids.value, self.so1.picking_ids.move_ids.value)

    def test_02_return_and_refund_ref_so(self):
        """
        Sell a product. Create a customer invoice.
        Then create an RMA to return it and refund to the customer
        """
        customer_view = self.env.ref("rma_sale.view_rma_line_form")
        so_line = self.so1.order_line.filtered(
            lambda r: r.product_id == self.product_fifo_1
        )
        rma_line = Form(
            self.rma_line.with_context(customer=1).with_user(self.rma_basic_user),
            view=customer_view.id,
        )
        rma_line.partner_id = self.so1.partner_id
        rma_line.sale_line_id = so_line
        rma_line.operation_id = self.operation_receive_refund
        rma_line.price_unit = 4356  # This should never be used
        rma_line = rma_line.save()
        rma_line.action_rma_to_approve()
        self._receive_rma(rma_line)
        make_refund = self.rma_refund_wiz.with_context(
            **{
                "customer": True,
                "active_ids": rma_line.ids,
                "active_model": "rma.order.line",
            }
        ).create({"description": "Test refund"})
        make_refund.item_ids.qty_to_refund = 20
        make_refund.invoice_refund()
        refund = rma_line.refund_line_ids.move_id
        refund.action_post()
        self.assertEqual(refund.invoice_line_ids[0].price_unit, so_line.price_unit)
        self.assertEqual(refund.invoice_line_ids[0].currency_id, so_line.currency_id)
        cogs_lines = refund.line_ids.filtered(lambda line: line.display_type == "cogs")
        self.assertEqual(cogs_lines.rma_line_id, rma_line)
        self.assertAlmostEqual(sum(cogs_lines.mapped("balance")), 0.0)
        self.assertAlmostEqual(
            sum(cogs_lines.filtered(lambda line: line.balance > 0).mapped("balance")),
            self.so1.picking_ids.move_ids.value,
        )

    def test_03_return_and_refund_ref_inv(self):
        """
        Sell a product. Then create an RMA to return it and refund to the customer
        """
        customer_invoice = self.so1._create_invoices()
        customer_view = self.env.ref("rma_sale.view_rma_line_form")
        so_line = self.so1.order_line.filtered(
            lambda r: r.product_id == self.product_fifo_1
        )
        rma_line = Form(
            self.rma_line.with_context(customer=1).with_user(self.rma_basic_user),
            view=customer_view.id,
        )
        rma_line.partner_id = self.so1.partner_id
        rma_line.account_move_line_id = customer_invoice.invoice_line_ids[0]
        rma_line.operation_id = self.operation_receive_refund
        rma_line.price_unit = 4356  # This should never be used
        rma_line = rma_line.save()
        rma_line.action_rma_to_approve()
        self._receive_rma(rma_line)
        make_refund = self.rma_refund_wiz.with_context(
            **{
                "customer": True,
                "active_ids": rma_line.ids,
                "active_model": "rma.order.line",
            }
        ).create({"description": "Test refund"})
        make_refund.item_ids.qty_to_refund = 20
        make_refund.invoice_refund()
        refund = rma_line.refund_line_ids.move_id
        refund.action_post()
        self.assertEqual(refund.invoice_line_ids[0].price_unit, so_line.price_unit)
        self.assertEqual(refund.invoice_line_ids[0].currency_id, so_line.currency_id)
        cogs_lines = refund.line_ids.filtered(lambda line: line.display_type == "cogs")
        self.assertEqual(cogs_lines.rma_line_id, rma_line)
        self.assertAlmostEqual(sum(cogs_lines.mapped("balance")), 0.0)
        self.assertAlmostEqual(
            sum(cogs_lines.filtered(lambda line: line.balance > 0).mapped("balance")),
            self.so1.picking_ids.move_ids.value,
        )

    def _create_rma_from_so1(self, product):
        return self.rma_line.create(
            {
                "partner_id": self.so1.partner_id.id,
                "sale_line_id": self.so1.order_line.id,
                "product_id": product.id,
                "product_qty": 1,
                "uom_id": product.uom_id.id,
                "price_unit": 4356,
                "operation_id": self.operation_receive_refund.id,
                "in_route_id": self.operation_receive_refund.in_route_id.id,
                "out_route_id": self.operation_receive_refund.out_route_id.id,
                "in_warehouse_id": self.wh.id,
                "out_warehouse_id": self.wh.id,
                "location_id": self.stock_rma_location.id,
                "receipt_policy": "ordered",
                "refund_policy": "received",
            }
        )

    def test_04_cost_other_product(self):
        """
        Test the cost of the delivery is not used when the RMA is for another product
        """
        self.product_fifo_2.standard_price = 50
        rma_line = self._create_rma_from_so1(self.product_fifo_2)
        rma_line.action_rma_to_approve()
        self.assertEqual(self._receive_rma(rma_line).move_ids.value, 50)

    def test_05_cost_dropshipped(self):
        """
        Test the cost of a dropshipped delivery is used for its return
        """
        order = self.so1.copy()
        order.action_confirm()
        move = order.picking_ids.move_ids
        move.location_id = self.env.ref("stock.stock_location_suppliers")
        move.write({"quantity": 20, "picked": True})
        move._action_done()
        self.assertTrue(move._is_dropshipped())
        rma_line = self._create_rma_from_so1(self.product_fifo_1)
        rma_line.sale_line_id = order.order_line
        self.assertEqual(rma_line._get_price_unit(), 1234)
        rma_line.action_rma_to_approve()
        self.assertEqual(self._receive_rma(rma_line).move_ids.value, 1234)
