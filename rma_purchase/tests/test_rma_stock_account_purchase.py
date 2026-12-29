# Copyright 2017-22 ForgeFlow S.L.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo.fields import Date, Datetime
from odoo.tests import Form

# pylint: disable=odoo-addons-relative-import
from odoo.addons.rma_account.tests.test_rma_stock_account import TestRmaStockAccount


class TestRmaStockAccountPurchase(TestRmaStockAccount):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.anglo_saxon_accounting = True
        cls.pol_model = cls.env["purchase.order.line"]
        cls.po_model = cls.env["purchase.order"]
        cls.rma_operation_supplier_refund = cls.env.ref(
            "rma_account.rma_operation_supplier_refund"
        )
        acc_type = "expense"
        cls.account_price_diff = cls._create_account(
            acc_type, "Refund Price Difference Expense", "rpde", cls.company, False
        )

    def test_01_cost_from_po_move(self):
        """
        Test the price unit is taken from the cost of the stock move associated to
        the PO
        """
        # Create PO:
        self.product_fifo_1.standard_price = 1234
        po = self.po_model.create(
            {
                "partner_id": self.partner_id.id,
            }
        )
        pol_1 = self.pol_model.create(
            {
                "name": self.product_fifo_1.name,
                "order_id": po.id,
                "product_id": self.product_fifo_1.id,
                "product_qty": 20.0,
                "product_uom_id": self.product_fifo_1.uom_id.id,
                "price_unit": 100.0,
                "date_planned": Datetime.now(),
            }
        )
        po.button_confirm()
        self._do_picking(po.picking_ids)
        self.product_fifo_1.standard_price = 1234  # this should not be taken
        supplier_view = self.env.ref("rma_purchase.view_rma_line_form")
        rma_line = Form(
            self.rma_line.with_context(supplier=1).with_user(self.rma_basic_user),
            view=supplier_view.id,
        )
        rma_line.partner_id = po.partner_id
        rma_line.purchase_order_line_id = pol_1
        rma_line.price_unit = 4356
        rma_line = rma_line.save()
        rma_line.action_rma_to_approve()
        picking = self._deliver_rma(rma_line)
        # The price is not the standard price, is the value of the incoming move
        # of the PO
        self.assertEqual(
            picking.move_line_ids.move_id.value, po.picking_ids.move_ids.value
        )
        # Now forcing a refund to check the stock journals
        rma_line.refund_policy = "ordered"
        make_refund = (
            self.env["rma.refund"]
            .with_context(
                **{
                    "customer": True,
                    "active_ids": rma_line.ids,
                    "active_model": "rma.order.line",
                }
            )
            .create({"description": "Test refund"})
        )
        make_refund_res = make_refund.invoice_refund()
        refund_move = (
            self.env["account.move"]
            .browse(make_refund_res["res_id"])
            .line_ids.mapped("move_id")
        )
        refund_move.action_post()
        self.assertEqual(refund_move.state, "posted")

    def test_02_return_and_refund_ref_po(self):
        """
        Purchase a product.
        Then create an RMA to return it and get the refund from the supplier
        """
        self.product_fifo_1.standard_price = 1234
        po = self.po_model.create(
            {
                "partner_id": self.partner_id.id,
            }
        )
        pol_1 = self.pol_model.create(
            {
                "name": self.product_fifo_1.name,
                "order_id": po.id,
                "product_id": self.product_fifo_1.id,
                "product_qty": 20.0,
                "product_uom_id": self.product_fifo_1.uom_id.id,
                "price_unit": 100.0,
                "date_planned": Datetime.now(),
            }
        )
        po.button_confirm()
        self._do_picking(po.picking_ids)
        self.product_fifo_1.standard_price = 1234  # this should not be taken
        supplier_view = self.env.ref("rma_purchase.view_rma_line_form")
        rma_line = Form(
            self.rma_line.with_context(supplier=1).with_user(self.rma_basic_user),
            view=supplier_view.id,
        )
        rma_line.partner_id = po.partner_id
        rma_line.purchase_order_line_id = pol_1
        rma_line.price_unit = 4356
        rma_line.operation_id = self.rma_operation_supplier_refund
        rma_line = rma_line.save()
        rma_line.action_rma_to_approve()
        self._deliver_rma(rma_line)
        with Form(
            self.env["account.move"].with_context(default_move_type="in_refund")
        ) as bill_form:
            bill_form.partner_id = rma_line.partner_id
            bill_form.invoice_date = Date.today()
            bill_form.add_rma_line_id = rma_line
        bill = bill_form.save()
        bill.action_post()
        self.assertEqual(len(bill.invoice_line_ids), 1)
        self.assertEqual(bill.invoice_line_ids.rma_line_id, rma_line)
        self.assertEqual(bill.invoice_line_ids.price_unit, pol_1.price_unit)
        self.assertEqual(bill.invoice_line_ids.quantity, 20)

    def test_03_return_and_refund_diff_price_fifo(self):
        """
        Purchase a product.
        Then create an RMA to return it and get the refund from the supplier with
        a different price than the original purchase price
        """
        account_pd = self.account_price_diff
        self.product_fifo_1.categ_id.update(
            {
                "property_price_difference_account_id": account_pd,
            }
        )
        self.product_fifo_1.standard_price = 1234
        po = self.po_model.create(
            {
                "partner_id": self.partner_id.id,
            }
        )
        pol_1 = self.pol_model.create(
            {
                "name": self.product_fifo_1.name,
                "order_id": po.id,
                "product_id": self.product_fifo_1.id,
                "product_qty": 10.0,
                "product_uom_id": self.product_fifo_1.uom_id.id,
                "price_unit": 100.0,
                "date_planned": Datetime.now(),
            }
        )
        po.button_confirm()
        self._do_picking(po.picking_ids)
        self.product_fifo_1.standard_price = 1234  # this should not be taken
        supplier_view = self.env.ref("rma_purchase.view_rma_line_form")
        rma_line = Form(
            self.rma_line.with_context(supplier=1).with_user(self.rma_basic_user),
            view=supplier_view.id,
        )
        rma_line.partner_id = po.partner_id
        rma_line.purchase_order_line_id = pol_1
        rma_line.price_unit = 4356
        rma_line.operation_id = self.rma_operation_supplier_refund
        rma_line = rma_line.save()
        rma_line.action_rma_to_approve()
        self._deliver_rma(rma_line)

        with Form(
            self.env["account.move"].with_context(default_move_type="in_refund")
        ) as bill_form:
            bill_form.partner_id = rma_line.partner_id
            bill_form.invoice_date = Date.today()
            bill_form.add_rma_line_id = rma_line
        bill = bill_form.save()
        bill_form = Form(bill)
        with bill_form.invoice_line_ids.edit(0) as line_form:
            line_form.price_unit = 110
        bill = bill_form.save()
        bill.action_post()
        self.assertEqual(len(bill.invoice_line_ids), 1)
        self.assertEqual(bill.invoice_line_ids.rma_line_id, rma_line)
        price_diff_amls = self.env["account.move.line"].search(
            [
                ("account_id", "=", self.account_price_diff.id),
                ("rma_line_id", "=", rma_line.id),
            ]
        )
        self.assertFalse(price_diff_amls)

    def test_04_return_and_refund_diff_price_standard(self):
        """
        Same than test_03 but for standard cost
        """
        # extra variable to pass pre-commit
        account_pd = self.account_price_diff
        self.product_fifo_1.categ_id.update(
            {
                "property_price_difference_account_id": account_pd,
                "property_cost_method": "standard",
            }
        )
        self.product_fifo_1.standard_price = 100
        po = self.po_model.create(
            {
                "partner_id": self.partner_id.id,
            }
        )
        pol_1 = self.pol_model.create(
            {
                "name": self.product_fifo_1.name,
                "order_id": po.id,
                "product_id": self.product_fifo_1.id,
                "product_qty": 10.0,
                "product_uom_id": self.product_fifo_1.uom_id.id,
                "price_unit": 100.0,
                "date_planned": Datetime.now(),
            }
        )
        po.button_confirm()
        self._do_picking(po.picking_ids)
        supplier_view = self.env.ref("rma_purchase.view_rma_line_form")
        rma_line = Form(
            self.rma_line.with_context(supplier=1).with_user(self.rma_basic_user),
            view=supplier_view.id,
        )
        rma_line.partner_id = po.partner_id
        rma_line.purchase_order_line_id = pol_1
        rma_line.operation_id = self.rma_operation_supplier_refund
        rma_line = rma_line.save()
        rma_line.action_rma_to_approve()
        self._deliver_rma(rma_line)
        with Form(
            self.env["account.move"].with_context(default_move_type="in_refund")
        ) as bill_form:
            bill_form.partner_id = rma_line.partner_id
            bill_form.invoice_date = Date.today()
            bill_form.add_rma_line_id = rma_line
        bill = bill_form.save()
        bill_form = Form(bill)
        with bill_form.invoice_line_ids.edit(0) as line_form:
            line_form.price_unit = 110
        bill = bill_form.save()
        bill.action_post()
        self.assertEqual(len(bill.invoice_line_ids), 1)
        self.assertEqual(bill.invoice_line_ids.rma_line_id, rma_line)
        price_diff_amls = self.env["account.move.line"].search(
            [
                ("account_id", "=", self.account_price_diff.id),
                ("rma_line_id", "=", rma_line.id),
            ]
        )
        self.assertEqual(sum(price_diff_amls.mapped("balance")), -100)

    def test_05_refund_without_description(self):
        """
        Test a refund whose RMA line has no description can be posted
        """
        rma_line = self._create_rma_from_move(
            [(self.product_fifo_1, 1)], "customer", self.customer, dropship=False
        ).rma_line_ids
        rma_line.action_rma_to_approve()
        self._receive_rma(rma_line)
        self.rma_refund_wiz.with_context(
            customer=True, active_ids=rma_line.ids, active_model="rma.order.line"
        ).create({"description": "Test refund"}).invoice_refund()
        refund = rma_line.refund_line_ids.move_id
        refund.invoice_line_ids.name = False
        refund.action_post()
        self.assertEqual(refund.state, "posted")

    def _create_received_po(self, dropship=False, price_unit=100):
        po = self.po_model.create(
            {
                "partner_id": self.partner_id.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": self.product_fifo_1.id,
                            "product_qty": 10,
                            "price_unit": price_unit,
                        },
                    )
                ],
            }
        )
        po.button_confirm()
        if dropship:
            po.picking_ids.move_ids.location_dest_id = self.env.ref(
                "stock.stock_location_customers"
            )
        self._do_picking(po.picking_ids)
        return po

    def _create_rma_from_po(self, po, product):
        return self.rma_line.new(
            {
                "type": "supplier",
                "partner_id": po.partner_id.id,
                "purchase_order_line_id": po.order_line.id,
                "product_id": product.id,
            }
        )

    def test_10_cost_after_vendor_return(self):
        """
        Test the cost is the one of the receipts even if everything was returned
        """
        po = self._create_received_po()
        self.product_fifo_1.standard_price = 1234
        rma_line = self._create_rma_from_po(po, self.product_fifo_1)
        self.assertEqual(rma_line._get_price_unit(), 100)
        return_wizard = (
            self.env["stock.return.picking"]
            .with_context(active_id=po.picking_ids.id, active_model="stock.picking")
            .create({})
        )
        return_wizard.product_return_moves.quantity = 10
        return_picking = self.env["stock.picking"].browse(
            return_wizard.action_create_returns()["res_id"]
        )
        self._do_picking(return_picking)
        self.assertEqual(len(po.order_line.move_ids), 2)
        self.assertEqual(rma_line._get_price_unit(), 100)

    def test_11_cost_other_product(self):
        """
        Test the cost of the receipt is not used when the RMA is for another product
        """
        po = self._create_received_po()
        self.product_fifo_2.standard_price = 50
        rma_line = self._create_rma_from_po(po, self.product_fifo_2)
        self.assertEqual(rma_line._get_price_unit(), 50)

    def test_12_cost_dropshipped(self):
        """
        Test the cost of a dropshipped purchase is the one of the purchase
        """
        self.product_fifo_1.standard_price = 1234
        po = self._create_received_po(dropship=True)
        self.assertTrue(po.order_line.move_ids._is_dropshipped())
        rma_line = self._create_rma_from_po(po, self.product_fifo_1)
        self.assertEqual(rma_line._get_price_unit(), 100)

    def test_13_replacement_cost(self):
        """
        Test the replacement of the supplier is valued at the cost of the purchase,
        even if the product was purchased later at another one
        """
        for origin in ("purchase", "bill"):
            with self.subTest(origin=origin):
                po = self._create_received_po()
                po.action_create_invoice()
                po.invoice_ids.invoice_date = Date.today()
                po.invoice_ids.action_post()
                self._create_received_po(price_unit=200)
                rma = self.env["rma.order"].create(
                    {"partner_id": po.partner_id.id, "type": "supplier"}
                )
                self.env["rma_add_purchase"].with_context(
                    supplier=True, active_ids=rma.ids, active_model="rma.order"
                ).create(
                    {
                        "purchase_id": po.id,
                        "purchase_line_ids": [(6, 0, po.order_line.ids)],
                    }
                ).add_lines()
                rma_line = rma.rma_line_ids
                rma_line.product_qty = 2
                if origin == "bill":
                    rma_line.purchase_order_line_id = False
                    rma_line.account_move_line_id = po.invoice_ids.invoice_line_ids
                rma_line.action_rma_to_approve()
                self._deliver_rma(rma_line)
                self.assertEqual(self._receive_rma(rma_line).move_ids.value, 200)
