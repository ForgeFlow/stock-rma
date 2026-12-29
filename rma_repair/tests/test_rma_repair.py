# Copyright 2020-21 ForgeFlow S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import fields
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestRmaRepair(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.rma_obj = cls.env["rma.order"]
        cls.rma_line_obj = cls.env["rma.order.line"]
        cls.rma_op = cls.env["rma.operation"]
        cls.rma_add_invoice_wiz = cls.env["rma_add_account_move"]
        cls.rma_make_repair_wiz = cls.env["rma.order.line.make.repair"]
        cls.rma_make_picking = cls.env["rma_make_picking.wizard"]
        cls.acc_obj = cls.env["account.account"]
        cls.inv_obj = cls.env["account.move"]
        cls.invl_obj = cls.env["account.move.line"]
        cls.product_obj = cls.env["product.product"]
        cls.partner_obj = cls.env["res.partner"]
        cls.acc_bank_stmt_model = cls.env["account.bank.statement"]
        cls.rma_route_cust = cls.env.ref("rma.route_rma_customer")

        # Create partners
        cls.customer1 = cls.partner_obj.create({"name": "Customer 1"})

        # Create routes
        cls.wh = cls.env.ref("stock.warehouse0")
        cls.stock_rma_location = cls.wh.lot_rma_id
        cls.repair_loc = cls.env["stock.location"].create(
            {
                "name": "WH Repair Location",
                "location_id": cls.wh.view_location_id.id,
            }
        )
        cls.repair_picking_type = cls.env["stock.picking.type"].create(
            {
                "name": "RMA Repairs",
                "code": "repair_operation",
                "sequence_code": "RMA-RO",
                "warehouse_id": cls.wh.id,
                "default_product_location_src_id": cls.repair_loc.id,
                "default_product_location_dest_id": cls.wh.lot_stock_id.id,
                "default_location_src_id": cls.wh.lot_stock_id.id,
            }
        )
        cls.env["stock.rule"].create(
            {
                "name": "customer => rma loc",
                "action": "pull",
                "picking_type_id": cls.env["stock.picking.type"]
                .create(
                    {
                        "name": "Customer In",
                        "code": "incoming",
                        "sequence_code": "RMA CUS IN",
                        "warehouse_id": cls.wh.id,
                        "default_location_src_id": cls.env.ref(
                            "stock.stock_location_customers"
                        ).id,
                        "default_location_dest_id": cls.stock_rma_location.id,
                    }
                )
                .id,
                "location_src_id": cls.env.ref("stock.stock_location_customers").id,
                "location_dest_id": cls.stock_rma_location.id,
                "procure_method": "make_to_stock",
                "route_id": cls.rma_route_cust.id,
                "warehouse_id": cls.wh.id,
            }
        )
        cls.repair_route = cls.env["stock.route"].create(
            {
                "name": "Transfer RMA to Repair",
                "rma_selectable": True,
                "sequence": 10,
            }
        )

        cls.env["stock.rule"].create(
            {
                "name": "Transfer",
                "route_id": cls.repair_route.id,
                "location_src_id": cls.stock_rma_location.id,
                "location_dest_id": cls.repair_loc.id,
                "location_dest_from_rule": True,
                "action": "pull",
                "picking_type_id": cls.wh.int_type_id.id,
                "procure_method": "make_to_stock",
                "warehouse_id": cls.wh.id,
            }
        )

        # Create RMA group and operation:
        cls.rma_group_customer = cls.rma_obj.create(
            {"partner_id": cls.customer1.id, "type": "customer"}
        )
        cls.operation_1 = cls.rma_op.create(
            {
                "code": "TEST",
                "name": "Repair afer receive",
                "type": "customer",
                "receipt_policy": "ordered",
                "repair_type": "received",
                "in_route_id": cls.rma_route_cust.id,
                "out_route_id": cls.rma_route_cust.id,
                "repair_picking_type_id": cls.repair_picking_type.id,
                "repair_route_id": cls.repair_route.id,
            }
        )
        cls.operation_2 = cls.rma_op.create(
            {
                "code": "TEST",
                "name": "Repair on order",
                "type": "customer",
                "receipt_policy": "ordered",
                "repair_type": "ordered",
                "in_route_id": cls.rma_route_cust.id,
                "out_route_id": cls.rma_route_cust.id,
                "repair_picking_type_id": cls.repair_picking_type.id,
                "repair_route_id": cls.repair_route.id,
            }
        )
        cls.operation_3 = cls.rma_op.create(
            {
                "code": "TEST",
                "name": "Deliver after repair",
                "type": "customer",
                "receipt_policy": "ordered",
                "repair_type": "ordered",
                "delivery_policy": "repair",
                "in_route_id": cls.rma_route_cust.id,
                "out_route_id": cls.rma_route_cust.id,
                "repair_picking_type_id": cls.repair_picking_type.id,
                "repair_route_id": cls.repair_route.id,
            }
        )
        # Create products
        cls.product_1 = cls.product_obj.create(
            {
                "name": "Test Product 1",
                "is_storable": True,
                "list_price": 100.0,
                "rma_customer_operation_id": cls.operation_1.id,
            }
        )
        cls.product_2 = cls.product_obj.create(
            {
                "name": "Test Product 2",
                "is_storable": True,
                "list_price": 150.0,
                "rma_customer_operation_id": cls.operation_2.id,
            }
        )
        cls.product_3 = cls.product_obj.create(
            {
                "name": "Test Product 3",
                "is_storable": True,
                "list_price": 1.0,
                "rma_customer_operation_id": cls.operation_3.id,
            }
        )
        # Create Invoices:

        cls.company_id = cls.env.user.company_id
        cls.currency_id = cls.company_id.currency_id

        cls.inv_customer = cls.env["account.move"].create(
            [
                {
                    "move_type": "out_invoice",
                    "partner_id": cls.customer1.id,
                    "invoice_date": fields.Date.from_string("2016-01-01"),
                    "currency_id": cls.currency_id.id,
                    "invoice_line_ids": [
                        (
                            0,
                            None,
                            {
                                "product_id": cls.product_1.id,
                                "product_uom_id": cls.product_1.uom_id.id,
                                "quantity": 12,
                                "price_unit": 1000,
                            },
                        ),
                        (
                            0,
                            None,
                            {
                                "product_id": cls.product_2.id,
                                "product_uom_id": cls.product_2.uom_id.id,
                                "quantity": 15.0,
                                "price_unit": 150.0,
                            },
                        ),
                        (
                            0,
                            None,
                            {
                                "product_id": cls.product_3.id,
                                "product_uom_id": cls.product_3.uom_id.id,
                                "quantity": 1,
                                "price_unit": 1000,
                            },
                        ),
                    ],
                }
            ]
        )

        cls.inv_line_1 = cls.inv_customer.invoice_line_ids[0]
        cls.inv_line_2 = cls.inv_customer.invoice_line_ids[1]
        cls.inv_line_3 = cls.inv_customer.invoice_line_ids[2]

        cls.bank_journal = cls.env["account.journal"].search(
            [("type", "=", "bank")], limit=1
        )
        cls.material = cls.product_obj.create(
            {"name": "Materials", "is_storable": True}
        )

        cls.material.product_tmpl_id.standard_price = 10
        cls.stock_location = cls.env.ref("stock.stock_location_stock")

    def _add_invoice_lines(self):
        add_inv = self.rma_add_invoice_wiz.with_context(
            customer=True,
            active_ids=self.rma_group_customer.id,
            active_model="rma.order",
        ).create({"line_ids": [(6, 0, self.inv_customer.invoice_line_ids.ids)]})
        add_inv.add_lines()

    def _make_repair(self, rma):
        make_repair = self.rma_make_repair_wiz.with_context(
            customer=True, active_ids=rma.ids, active_model="rma.order.line"
        ).new()
        make_repair.make_repair_order()

    def _get_stock(self, product, location):
        return sum(
            self.env["stock.quant"]
            .search(
                [("product_id", "=", product.id), ("location_id", "=", location.id)]
            )
            .mapped("quantity")
        )

    def test_01_add_from_invoice_customer(self):
        """Test wizard to create RMA from a customer invoice."""
        self._add_invoice_lines()
        self.assertEqual(len(self.rma_group_customer.rma_line_ids), 3)
        rma_1 = self.rma_group_customer.rma_line_ids.filtered(
            lambda r: r.product_id == self.product_1
        )
        rma_1.repair_type = self.operation_1.repair_type
        self.assertEqual(
            rma_1.operation_id, self.operation_1, "Operation should be operation_1"
        )
        rma_2 = self.rma_group_customer.rma_line_ids.filtered(
            lambda r: r.product_id == self.product_2
        )
        rma_2.repair_type = self.operation_2.repair_type
        self.assertEqual(
            rma_2.operation_id, self.operation_2, "Operation should be operation_2"
        )

    def test_02_rma_repair_operation(self):
        """Test RMA quantities using repair operations."""
        self._add_invoice_lines()
        # Received repair_type:
        rma_1 = self.rma_group_customer.rma_line_ids.filtered(
            lambda r: r.product_id == self.product_1
        )
        self.assertEqual(
            rma_1.operation_id.repair_type, "received", "Incorrect Repair operation"
        )
        self.assertEqual(rma_1.qty_to_repair, 0.0, "Quantity to repair should be 0.0")
        # Ordered repair_type:
        rma_2 = self.rma_group_customer.rma_line_ids.filtered(
            lambda r: r.product_id == self.product_2
        )
        self.assertEqual(
            rma_2.operation_id.repair_type, "ordered", "Incorrect Repair operation"
        )
        self.assertEqual(rma_2.qty_to_repair, 15.0)

    def test_03_create_repair_order(self):
        """Generate a Repair Order from a customer RMA."""
        self._add_invoice_lines()
        rma = self.rma_group_customer.rma_line_ids.filtered(
            lambda r: r.product_id == self.product_2
        )
        rma.action_rma_to_approve()
        rma.action_rma_approve()
        self.assertEqual(rma.repair_count, 0)
        self.assertEqual(rma.qty_to_repair, 15.0)
        self.assertEqual(rma.qty_repaired, 0.0)
        self.assertEqual(rma.repair_transfer_count, 0)
        self._make_repair(rma)
        rma._compute_repair_transfer_count()
        self.assertEqual(rma.repair_transfer_count, 1)
        repair_transfer_move = rma.move_ids.filtered(
            lambda x: x.forecasted_location_id == self.repair_loc
        )
        self.assertEqual(repair_transfer_move.location_id, self.stock_rma_location)
        self.assertEqual(repair_transfer_move.product_qty, 15.0)
        self.assertEqual(repair_transfer_move.reference_ids.rma_id, rma.rma_id)
        self.assertEqual(repair_transfer_move.product_id, rma.product_id)
        repair = rma.repair_ids
        self.assertEqual(repair.picking_type_id, self.repair_picking_type)
        self.assertEqual(repair.product_location_src_id, self.repair_loc)
        self.assertEqual(repair.location_id, self.wh.lot_stock_id)
        self.assertEqual(repair.uom_id, rma.uom_id)
        rma.repair_ids.action_validate()
        self.assertEqual(rma.repair_count, 1)
        self.assertEqual(rma.qty_to_repair, 0.0)
        self.assertEqual(rma.qty_repaired, 0.0)
        self.assertEqual(rma.qty_under_repair, 15.0)

    def test_04_deliver_after_repair(self):
        """Only deliver after repair"""
        self._add_invoice_lines()
        rma = self.rma_group_customer.rma_line_ids.filtered(
            lambda r: r.product_id == self.product_3
        )
        rma.operation_id = self.operation_3.id
        rma._onchange_operation_id()
        rma.action_rma_to_approve()
        rma.action_rma_approve()
        wizard = self.rma_make_picking.with_context(
            active_ids=rma.id,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        wizard._create_picking()
        res = rma.action_view_in_shipments()
        picking = self.env["stock.picking"].browse(res["res_id"])
        picking.action_assign()
        for mv in picking.move_ids:
            mv.quantity = mv.product_uom_qty
        picking._action_done()
        self.assertEqual(rma.repair_transfer_count, 0)
        self.assertEqual(rma.qty_to_deliver, 0.0)
        self._make_repair(rma)
        rma._compute_repair_transfer_count()
        self.assertEqual(rma.repair_transfer_count, 1)
        repair_transfer_move = rma.move_ids.filtered(
            lambda x: x.forecasted_location_id == self.repair_loc
        )
        self.assertEqual(repair_transfer_move.location_id, self.stock_rma_location)
        self.assertEqual(repair_transfer_move.product_id, rma.product_id)
        repair_transfer_move.picking_id.action_assign()
        repair_transfer_move.write({"quantity": 1, "picked": True})
        repair_transfer_move.picking_id._action_done()
        self.assertEqual(repair_transfer_move.state, "done")
        self.assertEqual(repair_transfer_move.location_dest_id, self.repair_loc)
        self.assertEqual(self._get_stock(rma.product_id, self.repair_loc), 1)
        stock_before = self._get_stock(rma.product_id, self.wh.lot_stock_id)
        repair = rma.repair_ids
        repair.action_validate()
        repair.action_repair_end()
        self.assertEqual(rma.qty_repaired, 1.0)
        self.assertEqual(rma.qty_to_deliver, 1.0)
        self.assertEqual(rma.qty_repaired, 1.0)
        self.assertEqual(rma.delivery_policy, "repair")
        self.assertEqual(rma.qty_delivered, 0.0)
        self.assertEqual(self._get_stock(rma.product_id, self.repair_loc), 0)
        self.assertEqual(
            self._get_stock(rma.product_id, self.wh.lot_stock_id), stock_before + 1
        )

    def test_05_repair_other_uom(self):
        """The repaired quantities are given in the unit of the RMA line."""
        self._add_invoice_lines()
        rma = self.rma_group_customer.rma_line_ids.filtered(
            lambda r: r.product_id == self.product_2
        )
        rma.action_rma_to_approve()
        rma.action_rma_approve()
        self._make_repair(rma)
        repair = rma.repair_ids
        self.assertEqual(rma.qty_under_repair, 15)
        repair.write(
            {"uom_id": self.env.ref("uom.product_uom_dozen").id, "product_qty": 1}
        )
        self.assertEqual(rma.qty_under_repair, 12)
        self.assertEqual(rma.qty_to_repair, 3)
        repair.action_validate()
        repair.action_repair_end()
        self.assertEqual(rma.qty_repaired, 12)
        self.assertEqual(rma.qty_under_repair, 0)
        self.assertEqual(rma.qty_to_repair, 3)

    def test_06_repair_line_without_address(self):
        """The transfer is created for a line without group nor delivery address."""
        rma = self.rma_line_obj.create(
            {
                "partner_id": self.customer1.id,
                "product_id": self.product_2.id,
                "product_qty": 2,
                "uom_id": self.product_2.uom_id.id,
                "operation_id": self.operation_2.id,
                "repair_type": "ordered",
                "in_route_id": self.rma_route_cust.id,
                "out_route_id": self.rma_route_cust.id,
                "in_warehouse_id": self.wh.id,
                "out_warehouse_id": self.wh.id,
                "location_id": self.stock_rma_location.id,
            }
        )
        self.assertFalse(rma.rma_id)
        self.assertFalse(rma.delivery_address_id)
        rma.action_rma_to_approve()
        rma.action_rma_approve()
        self.rma_make_repair_wiz.with_context(
            customer=True, active_ids=rma.ids, active_model="rma.order.line"
        ).new().make_repair_order()
        self.assertEqual(rma.move_ids.partner_id, self.customer1)
