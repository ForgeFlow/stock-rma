# © 2017 ForgeFlow
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, common


class TestRma(common.TransactionCase):
    """Test the routes and the quantities"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # models
        cls.rma_make_picking = cls.env["rma_make_picking.wizard"]
        cls.make_supplier_rma = cls.env["rma.make.supplier.rma"]
        cls.rma_add_stock_move = cls.env["rma_add_stock_move"]
        cls.product_ctg_model = cls.env["product.category"]
        cls.lot_obj = cls.env["stock.lot"]
        cls.package_obj = cls.env["stock.package"]
        cls.stockpicking = cls.env["stock.picking"]
        cls.rma = cls.env["rma.order"]
        cls.rma_line = cls.env["rma.order.line"]
        cls.rma_op = cls.env["rma.operation"]
        cls.product_product_model = cls.env["product.product"]
        cls.res_users_model = cls.env["res.users"]
        # References and records
        cls.rma_cust_replace_op_id = cls.env.ref("rma.rma_operation_customer_replace")
        cls.rma_sup_replace_op_id = cls.env.ref("rma.rma_operation_supplier_replace")
        cls.rma_ds_replace_op_id = cls.env.ref("rma.rma_operation_ds_replace")
        cls.customer_route = cls.env.ref("rma.route_rma_customer")
        cls.supplier_route = cls.env.ref("rma.route_rma_supplier")
        cls.dropship_route = cls.env.ref("rma.route_rma_dropship")
        cls.input_location = cls.env.ref("stock.stock_location_company")
        cls.output_location = cls.env.ref("stock.stock_location_output")
        cls.category = cls._create_product_category(
            "one_step", cls.rma_cust_replace_op_id, cls.rma_sup_replace_op_id
        )
        cls.product_id = cls._create_product("PT0")
        cls.product_1 = cls._create_product("PT1")
        cls.product_1_serial = cls._create_product("PT1 Serial", "serial")
        cls.product_1_lot = cls._create_product("PT1 Lot", "lot")
        cls.product_2 = cls._create_product("PT2")
        cls.product_3 = cls._create_product("PT3")
        cls.uom_unit = cls.env.ref("uom.product_uom_unit")
        cls.company = cls.env.company
        cls.company.group_rma_delivery_address = True
        cls.company.group_rma_lines = True

        cls.partner_id = cls.env["res.partner"].create(
            {
                "name": "Partner for RMA",
                "email": "partner_for_rma@example.com",
                "phone": "1234567890",
            }
        )
        cls.partner_id2 = cls.env["res.partner"].create(
            {
                "name": "Partner for RMA 2",
                "email": "partner_for_rma_2@example.com",
                "phone": "1234567890",
            }
        )
        cls.stock_location = cls.env.ref("stock.stock_location_stock")
        cls.wh = cls.env.ref("stock.warehouse0")
        cls.stock_rma_location = cls.wh.lot_rma_id
        cls.customer_location = cls.env.ref("stock.stock_location_customers")
        cls.supplier_location = cls.env.ref("stock.stock_location_suppliers")
        cls.product_uom_id = cls.env.ref("uom.product_uom_unit")
        cls.g_rma_customer_user = cls.env.ref("rma.group_rma_customer_user")
        cls.g_rma_supplier_user = cls.env.ref("rma.group_rma_supplier_user")
        cls.g_rma_manager = cls.env.ref("rma.group_rma_manager")
        cls.g_stock_user = cls.env.ref("stock.group_stock_user")
        cls.g_stock_manager = cls.env.ref("stock.group_stock_manager")

        cls.rma_basic_user = cls._create_user(
            "rma worker",
            [cls.g_stock_user, cls.g_rma_customer_user, cls.g_rma_supplier_user],
            cls.company,
        )
        cls.rma_manager_user = cls._create_user(
            "rma manager",
            [cls.g_stock_manager, cls.g_rma_manager],
            cls.company,
        )
        # Customer RMA:
        products2move = [(cls.product_1, 3), (cls.product_2, 5), (cls.product_3, 2)]
        cls.rma_customer_id = cls._create_rma_from_move(
            products2move, "customer", cls.partner_id, dropship=False
        )
        # Dropship:
        cls.rma_droship_id = cls._create_rma_from_move(
            products2move,
            "customer",
            cls.partner_id,
            dropship=True,
            supplier_address_id=cls.partner_id,
        )
        # Supplier RMA:
        cls.rma_supplier_id = cls._create_rma_from_move(
            products2move, "supplier", cls.partner_id, dropship=False
        )
        # create the basic stock rules, as Odoo does not load demo data in tests
        cls.customer_in_picking_type = cls.env["stock.picking.type"].create(
            {
                "name": "Customer In",
                "code": "incoming",
                "sequence_code": "RMA CUS IN",
                "warehouse_id": cls.wh.id,
                "company_id": cls.company.id,
                "default_location_src_id": cls.customer_location.id,
                "default_location_dest_id": cls.stock_rma_location.id,
            }
        )
        cls.customer_out_picking_type = cls.env["stock.picking.type"].create(
            {
                "name": "Customer Out",
                "code": "outgoing",
                "sequence_code": "RMA CUS OUT",
                "warehouse_id": cls.wh.id,
                "company_id": cls.company.id,
                "default_location_src_id": cls.stock_rma_location.id,
                "default_location_dest_id": cls.customer_location.id,
            }
        )
        cls.supplier_in_picking_type = cls.env["stock.picking.type"].create(
            {
                "name": "Supplier In",
                "code": "incoming",
                "sequence_code": "RMA SUP IN",
                "warehouse_id": cls.wh.id,
                "company_id": cls.company.id,
                "default_location_src_id": cls.supplier_location.id,
                "default_location_dest_id": cls.stock_rma_location.id,
            }
        )
        cls.supplier_out_picking_type = cls.env["stock.picking.type"].create(
            {
                "name": "Supplier Out",
                "code": "outgoing",
                "sequence_code": "RMA SUP OUT",
                "warehouse_id": cls.wh.id,
                "company_id": cls.company.id,
                "default_location_src_id": cls.stock_rma_location.id,
                "default_location_dest_id": cls.supplier_location.id,
            }
        )
        cls.customer_in_rule = cls.env["stock.rule"].create(
            {
                "name": "customer => rma loc",
                "action": "pull",
                "picking_type_id": cls.customer_in_picking_type.id,
                "location_src_id": cls.customer_location.id,
                "location_dest_id": cls.stock_rma_location.id,
                "procure_method": "make_to_stock",
                "route_id": cls.customer_route.id,
                "warehouse_id": cls.wh.id,
                "company_id": cls.wh.company_id.id,
            }
        )
        cls.customer_out_rule = cls.env["stock.rule"].create(
            {
                "name": "rma loc => customer",
                "action": "pull",
                "picking_type_id": cls.customer_out_picking_type.id,
                "location_src_id": cls.stock_rma_location.id,
                "location_dest_id": cls.customer_location.id,
                "procure_method": "make_to_stock",
                "route_id": cls.customer_route.id,
                "warehouse_id": cls.wh.id,
                "company_id": cls.wh.company_id.id,
            }
        )
        cls.customer_dropship_rule = cls.env["stock.rule"].create(
            {
                "name": "customer => supplier",
                "action": "pull",
                "picking_type_id": cls.customer_in_picking_type.id,
                "location_src_id": cls.customer_location.id,
                "location_dest_id": cls.supplier_location.id,
                "procure_method": "make_to_stock",
                "route_id": cls.dropship_route.id,
                "warehouse_id": cls.wh.id,
                "company_id": cls.wh.company_id.id,
            }
        )
        cls.supplier_dropship_rule = cls.env["stock.rule"].create(
            {
                "name": "supplier => customer",
                "action": "pull",
                "picking_type_id": cls.supplier_out_picking_type.id,
                "location_src_id": cls.supplier_location.id,
                "location_dest_id": cls.customer_location.id,
                "location_dest_from_rule": True,
                "procure_method": "make_to_stock",
                "route_id": cls.dropship_route.id,
                "warehouse_id": cls.wh.id,
                "company_id": cls.wh.company_id.id,
            }
        )
        cls.supplier_in_rule = cls.env["stock.rule"].create(
            {
                "name": "supplier => rma loc",
                "action": "pull",
                "picking_type_id": cls.supplier_in_picking_type.id,
                "location_src_id": cls.supplier_location.id,
                "location_dest_id": cls.stock_rma_location.id,
                "procure_method": "make_to_stock",
                "route_id": cls.supplier_route.id,
                "warehouse_id": cls.wh.id,
                "company_id": cls.wh.company_id.id,
            }
        )
        cls.supplier_out_rule = cls.env["stock.rule"].create(
            {
                "name": "rma loc => supplier",
                "action": "pull",
                "picking_type_id": cls.supplier_out_picking_type.id,
                "location_src_id": cls.stock_rma_location.id,
                "location_dest_id": cls.supplier_location.id,
                "procure_method": "make_to_stock",
                "route_id": cls.supplier_route.id,
                "warehouse_id": cls.wh.id,
                "company_id": cls.wh.company_id.id,
            }
        )
        # create rules to have multi step reception/shipment, unactive by default
        cls.test_rma_loc = cls.stock_rma_location.copy({"name": "rma loc shipping"})
        rma_route = cls.env.ref("rma.route_rma_customer")
        cls.rma_route_2steps_classic = rma_route.copy(
            {"name": "RMA Customer 2 Steps (classic test)", "rule_ids": False}
        )
        cls.rma_cust_replace_op_2sc_id = cls.rma_cust_replace_op_id.copy(
            {
                "name": "Replace After Receive 2steps (classic test)",
                "code": "RPL-C-2C",
                "in_route_id": cls.rma_route_2steps_classic.id,
            }
        )
        cls.rma_location = cls.env.ref("rma.location_rma")
        cls.op_type_cust_to_rma = cls.env.ref("rma.picking_type_rma_cust_in")
        cls.second_step_incoming_rule = cls.env["stock.rule"].create(
            {
                "name": "reception => rma loc shipping",
                "action": "pull",
                "picking_type_id": cls.op_type_cust_to_rma.id,
                "location_src_id": cls.wh.wh_input_stock_loc_id.id,
                "location_dest_id": cls.rma_location.id,
                "procure_method": "make_to_order",
                "route_id": cls.rma_route_2steps_classic.id,
                "warehouse_id": cls.wh.id,
                "company_id": cls.wh.company_id.id,
                "active": False,
                "sequence": 0,
            }
        )
        cls.second_step_outgoing_rule = cls.env["stock.rule"].create(
            {
                "name": "rma => reception",
                "action": "pull",
                "picking_type_id": cls.op_type_cust_to_rma.id,
                "location_src_id": cls.customer_location.id,
                "location_dest_id": cls.wh.wh_input_stock_loc_id.id,
                "procure_method": "make_to_stock",
                "route_id": cls.rma_route_2steps_classic.id,
                "warehouse_id": cls.wh.id,
                "company_id": cls.wh.company_id.id,
                "location_dest_from_rule": True,
                "active": False,
            }
        )

    @classmethod
    def _configure_2_steps_incoming_outgoing(cls):
        cls.second_step_incoming_rule.write({"active": True})
        cls.second_step_outgoing_rule.write({"active": True})

    @classmethod
    def _create_user(cls, login, groups, company):
        group_ids = [group.id for group in groups]
        user = cls.res_users_model.with_context(no_reset_password=True).create(
            {
                "name": login,
                "login": login,
                "email": "example@yourcompany.com",
                "company_id": company.id,
                "company_ids": [(4, company.id)],
                "group_ids": [(6, 0, group_ids)],
            }
        )
        return user

    @classmethod
    def _receive_rma(cls, rma_line_ids):
        wizard = cls.rma_make_picking.with_context(
            active_ids=rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        wizard._create_picking()
        pickings = rma_line_ids._get_in_pickings()
        pickings.action_assign()
        for picking in pickings:
            for mv in picking.move_ids:
                mv.quantity = mv.product_uom_qty
                mv.picked = True
        # In case of two step pickings, ship in two steps:
        while pickings.filtered(lambda p: p.state == "assigned"):
            pickings._action_done()
        return pickings

    @classmethod
    def _deliver_rma(cls, rma_line_ids):
        wizard = cls.rma_make_picking.with_context(
            active_ids=rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="outgoing",
            active_id=1,
        ).create({})
        wizard._create_picking()
        pickings = rma_line_ids._get_out_pickings()
        pickings.action_assign()
        for picking in pickings:
            for mv in picking.move_ids:
                mv.quantity = mv.product_uom_qty
                mv.picked = True
        pickings._action_done()
        return pickings

    @classmethod
    def _create_product_category(
        cls, rma_approval_policy, rma_customer_operation_id, rma_supplier_operation_id
    ):
        return cls.product_ctg_model.create(
            {
                "name": "Test category",
                "rma_approval_policy": rma_approval_policy,
                "rma_customer_operation_id": rma_customer_operation_id.id,
                "rma_supplier_operation_id": rma_supplier_operation_id.id,
            }
        )

    @classmethod
    def _create_product(cls, name, tracking=False):
        return cls.product_product_model.create(
            {
                "name": name,
                "categ_id": cls.category.id,
                "is_storable": True,
                "tracking": tracking,
            }
        )

    @classmethod
    def _create_picking(cls, partner, picking_type):
        return cls.stockpicking.create(
            {
                "partner_id": partner.id,
                "picking_type_id": picking_type.id,
                "location_id": cls.stock_location.id,
                "location_dest_id": cls.supplier_location.id,
            }
        )

    @classmethod
    def _do_picking(cls, picking):
        """Do picking with only one move on the given date."""
        picking.action_confirm()
        picking.action_assign()
        for ml in picking.move_ids:
            ml.filtered(lambda m: m.state != "waiting").quantity = ml.product_uom_qty
            ml.filtered(lambda m: m.state != "waiting").picked = True
        picking.button_validate()

    @classmethod
    def _create_inventory(cls, product, qty, location, lot_id=False, package_id=False):
        """
        Creates inventory of a product on a specific location, this will be used
        eventually to create a inventory at specific cost, that will be received in
        a customer RMA or delivered in a supplier RMA
        """
        inventory = (
            cls.env["stock.quant"]
            .create(
                {
                    "location_id": location.id,
                    "product_id": product.id,
                    "inventory_quantity": qty,
                    "lot_id": lot_id,
                    "package_id": package_id,
                }
            )
            .action_apply_inventory()
        )
        return inventory

    @classmethod
    def _get_picking_type(cls, wh, loc1, loc2):
        picking_type = cls.env["stock.picking.type"].search(
            [
                ("warehouse_id", "=", wh.id),
                ("default_location_src_id", "=", loc1.id),
                ("default_location_dest_id", "=", loc2.id),
            ],
            limit=1,
        )
        if picking_type:
            return picking_type
        picking_type = cls.env["stock.picking.type"].create(
            {
                "name": loc1.name + " to " + loc2.name,
                "sequence_code": loc1.name + " to " + loc2.name,
                "code": "incoming",
                "warehouse_id": wh.id,
                "default_location_src_id": loc1.id,
                "default_location_dest_id": loc2.id,
            }
        )
        return picking_type

    @classmethod
    def _create_rma_from_move(
        cls, products2move, r_type, partner, dropship, supplier_address_id=None
    ):
        moves = []
        if r_type == "customer":
            picking_type = cls._get_picking_type(
                cls.wh, cls.stock_location, cls.customer_location
            )
            picking = cls._create_picking(partner, picking_type)
            for item in products2move:
                product = item[0]
                product_qty = item[1]
                lot_id = len(item) >= 3 and item[2] or False
                origin_package_id = len(item) >= 4 and item[3] or False
                destination_package_id = len(item) >= 5 and item[4] or False
                cls._create_inventory(
                    product, product_qty, cls.stock_location, lot_id, origin_package_id
                )
                move_values = cls._prepare_move(
                    product,
                    product_qty,
                    cls.stock_location,
                    cls.customer_location,
                    picking,
                    lot_id,
                    origin_package_id=origin_package_id,
                    destination_package_id=destination_package_id,
                )
                moves.append(cls.env["stock.move"].create(move_values))
        else:
            picking_type = cls._get_picking_type(
                cls.wh, cls.supplier_location, cls.stock_rma_location
            )
            picking = cls._create_picking(partner, picking_type)
            for item in products2move:
                product = item[0]
                product_qty = item[1]
                lot_id = len(item) >= 3 and item[2] or False
                origin_package_id = len(item) >= 4 and item[3] or False
                destination_package_id = len(item) >= 5 and item[4] or False
                cls._create_inventory(
                    product, product_qty, cls.stock_location, lot_id, origin_package_id
                )
                move_values = cls._prepare_move(
                    product,
                    product_qty,
                    cls.supplier_location,
                    cls.stock_rma_location,
                    picking,
                    lot_id,
                    origin_package_id=origin_package_id,
                    destination_package_id=destination_package_id,
                )
                moves.append(cls.env["stock.move"].create(move_values))
        # Process the picking
        cls._do_picking(picking)
        # Create the RMA from the stock_move
        rma_id = cls.rma.with_user(cls.rma_basic_user).create(
            {
                "reference": "0001",
                "type": r_type,
                "partner_id": partner.id,
                "company_id": cls.env.ref("base.main_company").id,
            }
        )
        for move in moves:
            if r_type == "customer":
                wizard = cls.rma_add_stock_move.with_user(cls.rma_basic_user).new(
                    {
                        "move_ids": [(4, move.id)],
                        "rma_id": rma_id.id,
                        "partner_id": move.partner_id.id,
                    }
                )
                wizard.with_context(
                    move_ids=[(4, move.id)],
                    reference_move_id=move.id,
                    customer=True,
                    active_ids=rma_id.id,
                    partner_id=move.partner_id.id,
                    active_model="rma.order",
                ).default_get([str(move.id), str(cls.partner_id.id)])
                data = (
                    wizard.with_user(cls.rma_basic_user)
                    .with_context(customer=1)
                    ._prepare_rma_line_from_stock_move(
                        move, lot=len(move.lot_ids) == 1 and move.lot_ids[0] or False
                    )
                )

            else:
                wizard = cls.rma_add_stock_move.with_user(cls.rma_basic_user).new(
                    {
                        "move_ids": [(4, move.id)],
                        "rma_id": rma_id.id,
                        "partner_id": move.partner_id.id,
                    }
                )
                wizard.with_context(
                    move_ids=[(4, move.id)],
                    reference_move_id=move.id,
                    active_ids=rma_id.id,
                    partner_id=move.partner_id.id,
                    active_model="rma.order",
                ).default_get([str(move.id), str(cls.partner_id.id)])
                data = wizard.with_user(
                    cls.rma_basic_user
                )._prepare_rma_line_from_stock_move(
                    move, lot=len(move.lot_ids) == 1 and move.lot_ids[0] or False
                )
                data["type"] = "supplier"
            if dropship:
                data.update(
                    customer_to_supplier=dropship,
                    operation_id=cls.rma_ds_replace_op_id.id,
                    supplier_address_id=supplier_address_id.id,
                )
            cls.line = cls.rma_line.with_user(cls.rma_basic_user).create(data)
            cls.line._onchange_product_id()
            cls.line._onchange_operation_id()
            cls.line.action_rma_to_approve()
        rma_id._get_default_type()
        rma_id.action_view_in_shipments()
        rma_id.action_view_out_shipments()
        rma_id.action_view_lines()
        rma_id.partner_id.action_open_partner_rma()
        return rma_id

    @classmethod
    def _prepare_move(
        cls,
        product,
        qty,
        src,
        dest,
        picking_in,
        lot_id=False,
        origin_package_id=False,
        destination_package_id=False,
    ):
        location_id = src.id

        res = {
            "partner_id": picking_in.partner_id.id,
            "origin": picking_in.name,
            "company_id": picking_in.picking_type_id.warehouse_id.company_id.id,
            "product_id": product.id,
            "uom_id": product.uom_id.id,
            "state": "draft",
            "product_uom_qty": qty,
            "location_id": location_id,
            "location_dest_id": dest.id,
            "picking_id": picking_in.id,
            "price_unit": product.standard_price,
        }
        if lot_id or origin_package_id or destination_package_id:
            res.update(
                {
                    "move_line_ids": [
                        (
                            0,
                            0,
                            {
                                "picking_id": picking_in.id,
                                "product_id": product.id,
                                "uom_id": product.uom_id.id,
                                "quantity": qty,
                                "lot_id": lot_id,
                                "package_id": origin_package_id,
                                "result_package_id": destination_package_id,
                                "location_id": location_id,
                                "location_dest_id": dest.id,
                            },
                        )
                    ]
                }
            )
        return res

    def _check_equal_quantity(self, qty1, qty2, msg):
        self.assertEqual(qty1, qty2, msg)

    def test_01_rma_order_line(self):
        for line in self.rma_customer_id.rma_line_ids:
            line.with_context(default_rma_id=line.rma_id.id)._default_warehouse_id()
            line._default_location_id()
            line._onchange_delivery_address()
            line._compute_in_shipment_count()
            line._compute_out_shipment_count()

            # check assert if call reference_move_id onchange
            self.assertEqual(line.product_id, line.reference_move_id.product_id)
            self.assertEqual(line.product_qty, line.reference_move_id.product_uom_qty)
            self.assertEqual(
                line.location_id.location_id, line.reference_move_id.location_id
            )
            self.assertEqual(line.origin, line.reference_move_id.picking_id.name)
            self.assertEqual(
                line.delivery_address_id, line.reference_move_id.picking_id.partner_id
            )
            self.assertEqual(
                line.qty_to_receive, line.reference_move_id.product_uom_qty
            )
            line._onchange_product_id()
            line._onchange_operation_id()
            # check assert if call operation_id onchange
            self.assertEqual(line.operation_id.receipt_policy, line.receipt_policy)

            data = {"customer_to_supplier": line.customer_to_supplier}
            line = self.rma_line.new(data)
            line._onchange_receipt_policy()

            data = {"lot_id": line.lot_id.id}
            line = self.rma_line.new(data)
            line._onchange_lot_id()

            line.action_view_in_shipments()
            line.action_view_out_shipments()
            self.rma_customer_id.action_view_supplier_lines()
            with self.assertRaises(ValidationError):
                line.rma_id.partner_id = self.partner_id.id
                self.rma_customer_id.rma_line_ids[0].partner_id = self.partner_id2.id
        self.rma_customer_id.action_view_supplier_lines()

    def test_02_customer_rma(self):
        self.rma_customer_id.rma_line_ids.action_rma_to_approve()
        wizard = self.rma_make_picking.with_context(
            active_ids=self.rma_customer_id.rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        wizard._create_picking()
        res = self.rma_customer_id.rma_line_ids.action_view_in_shipments()
        self.assertTrue("res_id" in res, "Incorrect number of pickingscreated")
        picking = self.env["stock.picking"].browse(res["res_id"])
        self.assertEqual(len(picking), 1, "Incorrect number of pickings created")
        moves = picking.move_ids
        self.assertEqual(len(moves), 3, "Incorrect number of moves created")
        lines = self.rma_customer_id.rma_line_ids
        lines.env.invalidate_all()
        self.assertEqual(
            list(set(lines.mapped("qty_received"))), [0], "Wrong qty received"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_to_deliver"))), [0], "Wrong qty to deliver"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_outgoing"))), [0], "Wrong qty outgoing"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_delivered"))), [0], "Wrong qty delivered"
        )
        self.assertEqual(
            sum(lines.mapped("in_shipment_count")), 3, "Incorrect In Shipment Count"
        )
        self.assertEqual(
            sum(lines.mapped("out_shipment_count")), 0, "Incorrect Out Shipment Count"
        )
        self.assertEqual(
            self.rma_customer_id.in_shipment_count, 1, "Incorrect In Shipment Count"
        )
        self.assertEqual(
            self.rma_customer_id.out_shipment_count, 0, "Incorrect Out Shipment Count"
        )
        # product specific
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_to_receive,
            0,
            "Wrong qty to receive",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_incoming,
            3,
            "Wrong qty incoming",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_to_receive,
            0,
            "Wrong qty to receive",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_incoming,
            5,
            "Wrong qty incoming",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_to_receive,
            0,
            "Wrong qty to receive",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_incoming,
            2,
            "Wrong qty incoming",
        )
        picking.action_assign()
        for mv in picking.move_ids:
            mv.quantity = mv.product_uom_qty
            mv.picked = True
        picking._action_done()
        lines = self.rma_customer_id.rma_line_ids
        self.assertEqual(
            list(set(lines.mapped("qty_to_receive"))), [0], "Wrong qty to_receive"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_incoming"))), [0], "Wrong qty incoming"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_outgoing"))), [0], "Wrong qty outgoing"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_delivered"))), [0], "Wrong qty delivered"
        )
        # product specific
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_received,
            3,
            "Wrong qty received",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_to_deliver,
            3,
            "Wrong qty to_deliver",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_received,
            5,
            "Wrong qty received",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_to_deliver,
            5,
            "Wrong qty to_deliver",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_received,
            2,
            "Wrong qty received",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_to_deliver,
            2,
            "Wrong qty to_deliver",
        )

        wizard = self.rma_make_picking.with_context(
            active_id=1,
            active_ids=self.rma_customer_id.rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="outgoing",
        ).create({})
        wizard._create_picking()
        res = self.rma_customer_id.rma_line_ids.action_view_out_shipments()
        self.assertTrue("res_id" in res, "Incorrect number of pickingscreated")
        picking = self.env["stock.picking"].browse(res["res_id"])
        moves = picking.move_ids
        self.assertEqual(len(moves), 3, "Incorrect number of moves created")
        lines = self.rma_customer_id.rma_line_ids
        lines.env.invalidate_all()
        self.assertEqual(
            list(set(lines.mapped("qty_to_receive"))), [0], "Wrong qty to_receive"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_incoming"))), [0], "Wrong qty incoming"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_delivered"))), [0], "Wrong qty delivered"
        )
        self.assertEqual(
            sum(lines.mapped("in_shipment_count")), 3, "Incorrect In Shipment Count"
        )
        self.assertEqual(
            sum(lines.mapped("out_shipment_count")),
            3,
            "Incorrect Out Shipment Count",
        )
        self.assertEqual(
            self.rma_customer_id.in_shipment_count, 1, "Incorrect In Shipment Count"
        )
        self.assertEqual(
            self.rma_customer_id.out_shipment_count, 1, "Incorrect Out Shipment Count"
        )
        # product specific
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_to_deliver,
            0,
            "Wrong qty to_deliver",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_outgoing,
            3,
            "Wrong qty outgoing",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_to_deliver,
            0,
            "Wrong qty to_deliver",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_outgoing,
            5,
            "Wrong qty outgoing",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_to_deliver,
            0,
            "Wrong qty to_deliver",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_outgoing,
            2,
            "Wrong qty outgoing",
        )
        picking.action_assign()
        for mv in picking.move_ids:
            mv.quantity = mv.product_uom_qty
            mv.picked = True
        picking._action_done()
        lines = self.rma_customer_id.rma_line_ids
        self.assertEqual(
            list(set(lines.mapped("qty_to_receive"))), [0], "Wrong qty to_receive"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_incoming"))), [0], "Wrong qty incoming"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_outgoing"))), [0], "Wrong qty_outgoing"
        )
        # product specific
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_received,
            3,
            "Wrong qty_received",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_delivered,
            3,
            "Wrong qty_delivered",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_received,
            5,
            "Wrong qty_received",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_delivered,
            5,
            "Wrong qty_delivered",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_received,
            2,
            "Wrong qty_received",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_delivered,
            2,
            "Wrong qty_delivered",
        )
        self.rma_customer_id.rma_line_ids.action_rma_done()
        self.assertEqual(
            self.rma_customer_id.rma_line_ids.mapped("state"),
            ["done", "done", "done"],
            "Wrong State",
        )
        self.rma_customer_id.action_view_in_shipments()
        self.rma_customer_id.action_view_out_shipments()
        self.rma_customer_id.action_view_lines()

    # DROPSHIP
    def test_03_dropship(self):
        for line in self.rma_droship_id.rma_line_ids:
            line.operation_id = self.rma_ds_replace_op_id
            line._onchange_operation_id()
            line._onchange_delivery_address()
            line.action_rma_to_approve()
            line.action_rma_approve()
        wizard = self.rma_make_picking.with_context(
            active_id=1,
            active_ids=self.rma_droship_id.rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="incoming",
        ).create({})
        wizard._create_picking()
        res = self.rma_droship_id.rma_line_ids.action_view_in_shipments()
        self.assertTrue("res_id" in res, "Incorrect number of pickings created")
        picking = self.env["stock.picking"].browse(res["res_id"])
        self.assertEqual(len(picking), 1, "Incorrect number of pickings created")
        moves = picking.move_ids
        self.assertEqual(len(moves), 3, "Incorrect number of moves created")
        lines = self.rma_droship_id.rma_line_ids
        lines.env.invalidate_all()
        self.assertEqual(
            sum(lines.mapped("in_shipment_count")), 3, "Incorrect In Shipment Count"
        )
        self.assertEqual(
            sum(lines.mapped("out_shipment_count")), 0, "Incorrect Out Shipment Count"
        )
        self.assertEqual(
            self.rma_droship_id.in_shipment_count, 1, "Incorrect In Shipment Count"
        )
        self.assertEqual(
            self.rma_droship_id.out_shipment_count, 0, "Incorrect Out Shipment Count"
        )
        wizard = self.make_supplier_rma.with_context(
            active_ids=self.rma_droship_id.rma_line_ids.ids,
            active_model="rma.order.line",
            active_id=1,
        ).create({})
        wizard.make_supplier_rma()
        lines = self.rma_droship_id.rma_line_ids.mapped("supplier_rma_line_ids")
        lines.env.invalidate_all()
        self.assertEqual(
            list(set(lines.mapped("qty_received"))), [0], "Wrong qty_received"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_outgoing"))), [0], "Wrong qty_outgoing"
        )
        self.assertEqual(list(set(lines.mapped("qty_delivered"))), [0], "qty_delivered")
        # product specific
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_to_deliver,
            3,
            "Wrong qty_to_deliver",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_to_deliver,
            5,
            "Wrong qty_to_deliver",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_to_deliver,
            2,
            "Wrong qty_to_deliver",
        )
        lines = self.rma_droship_id.rma_line_ids
        lines.env.invalidate_all()
        self._check_equal_quantity(
            lines.filtered(
                lambda x: x.product_id == self.product_1
            ).qty_in_supplier_rma,
            3,
            "Wrong qty_in_supplier_rma",
        )
        self._check_equal_quantity(
            lines.filtered(
                lambda x: x.product_id == self.product_2
            ).qty_in_supplier_rma,
            5,
            "Wrong qty_in_supplier_rma",
        )
        self._check_equal_quantity(
            lines.filtered(
                lambda x: x.product_id == self.product_3
            ).qty_in_supplier_rma,
            2,
            "Wrong qty_in_supplier_rma",
        )
        self.assertEqual(
            list(set(lines.mapped("qty_to_supplier_rma"))),
            [0],
            "Wrong qty_to_supplier_rma",
        )
        for line in self.rma_droship_id.rma_line_ids:
            line.action_rma_done()
            self.assertEqual(line.mapped("state"), ["done"], "Wrong State")

    # Supplier RMA
    def test_04_supplier_rma(self):
        self.rma_supplier_id.rma_line_ids.action_rma_to_approve()
        self.rma_supplier_id.rma_line_ids.operation_id = self.rma_sup_replace_op_id
        self.rma_supplier_id.rma_line_ids._onchange_operation_id()
        self.rma_supplier_id.rma_line_ids._onchange_delivery_address()
        wizard = self.rma_make_picking.with_context(
            active_ids=self.rma_supplier_id.rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="outgoing",
            active_id=2,
        ).create({})
        wizard._create_picking()
        picking = self.rma_supplier_id.rma_line_ids._get_out_pickings()
        partner = picking.partner_id
        self.assertEqual(
            partner, self.rma_supplier_id.partner_id, "Partner is not correct"
        )
        moves = picking.move_ids
        self.assertEqual(len(moves), 3, "Incorrect number of moves created")

        lines = self.rma_supplier_id.rma_line_ids
        lines.env.invalidate_all()
        self.assertEqual(
            list(set(lines.mapped("qty_received"))), [0], "Wrong qty_received"
        )
        self.assertEqual(list(set(lines.mapped("qty_delivered"))), [0], "qty_delivered")
        self.assertEqual(
            sum(lines.mapped("in_shipment_count")), 0, "Incorrect In Shipment Count"
        )
        self.assertEqual(
            sum(lines.mapped("out_shipment_count")), 3, "Incorrect Out Shipment Count"
        )
        self.assertEqual(
            self.rma_supplier_id.in_shipment_count, 0, "Incorrect In Shipment Count"
        )
        self.assertEqual(
            self.rma_supplier_id.out_shipment_count, 1, "Incorrect Out Shipment Count"
        )
        # product specific
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_to_receive,
            3,
            "Wrong qty_to_receive",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_to_deliver,
            0,
            "Wrong qty_to_deliver",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_to_receive,
            5,
            "Wrong qty_to_receive",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_to_deliver,
            0,
            "Wrong qty_to_deliver",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_to_receive,
            2,
            "Wrong qty_to_receive",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_to_deliver,
            0,
            "Wrong qty_to_deliver",
        )
        self.assertEqual(
            list(set(lines.mapped("qty_incoming"))), [0], "Wrong qty_incoming"
        )
        picking.action_assign()
        for mv in picking.move_ids:
            mv.quantity = mv.product_uom_qty
            mv.picked = True
        picking._action_done()
        self.assertEqual(
            list(set(lines.mapped("qty_incoming"))), [0], "Wrong qty_incoming"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_to_deliver"))), [0], "Wrong qty_to_deliver"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_received"))), [0], "Wrong qty_received"
        )
        self.assertEqual(list(set(lines.mapped("qty_outgoing"))), [0], "qty_outgoing")
        # product specific
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_delivered,
            3,
            "Wrong qty_delivered",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_to_receive,
            3,
            "Wrong qty_to_receive",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_received,
            0,
            "Wrong qty_received",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_delivered,
            5,
            "Wrong qty_delivered",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_received,
            0,
            "Wrong qty_received",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_delivered,
            2,
            "Wrong qty_delivered",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_received,
            0,
            "Wrong qty_received",
        )
        wizard = self.rma_make_picking.with_context(
            active_id=1,
            active_ids=self.rma_supplier_id.rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="incoming",
        ).create({})
        wizard._create_picking()
        res = self.rma_supplier_id.rma_line_ids.action_view_in_shipments()
        self.assertTrue("res_id" in res, "Incorrect number of pickingscreated")
        pickings = self.env["stock.picking"].browse(res["res_id"])
        self.assertEqual(len(pickings), 1, "Incorrect number of pickings created")
        picking_in = pickings[0]
        partner = picking_in.partner_id
        self.assertTrue(partner, "Partner is not defined or False")
        moves = picking.move_ids
        self.assertEqual(len(moves), 3, "Incorrect number of moves created")

        lines = self.rma_supplier_id.rma_line_ids
        lines.env.invalidate_all()
        self.assertEqual(
            list(set(lines.mapped("qty_to_deliver"))), [0], "qty_to_deliver"
        )
        self.assertEqual(
            sum(lines.mapped("in_shipment_count")), 3, "Incorrect In Shipment Count"
        )
        self.assertEqual(
            sum(lines.mapped("out_shipment_count")), 3, "Incorrect Out Shipment Count"
        )
        self.assertEqual(
            self.rma_supplier_id.in_shipment_count, 1, "Incorrect In Shipment Count"
        )
        self.assertEqual(
            self.rma_supplier_id.out_shipment_count, 1, "Incorrect Out Shipment Count"
        )
        # product specific
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_incoming,
            3,
            "Wrong qty_incoming",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_incoming,
            5,
            "Wrong qty_incoming",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_incoming,
            2,
            "Wrong qty_incoming",
        )
        picking_in.action_confirm()
        picking_in.action_assign()
        for mv in picking_in.move_line_ids:
            mv.quantity = mv.quantity_product_uom
            mv.picked = True
        picking_in._action_done()
        self.assertEqual(
            list(set(lines.mapped("qty_outgoing"))), [0], "Wrong qty_outgoing"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_incoming"))), [0], "Wrong qty_incoming"
        )
        self.assertEqual(
            list(set(lines.mapped("qty_to_deliver"))), [0], "qty_to_deliver"
        )

        # product specific
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_delivered,
            3,
            "Wrong qty_delivered",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_1).qty_received,
            3,
            "Wrong qty_received",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_delivered,
            5,
            "Wrong qty_delivered",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_2).qty_received,
            5,
            "Wrong qty_received",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_delivered,
            2,
            "Wrong qty_delivered",
        )
        self._check_equal_quantity(
            lines.filtered(lambda x: x.product_id == self.product_3).qty_received,
            2,
            "Wrong qty_received",
        )
        for line in self.rma_supplier_id.rma_line_ids:
            line.action_rma_done()
            self.assertEqual(line.state, "done", "Wrong State")

    def test_05_rma_order_line(self):
        """Property rma_customer_operation_id on product or product category
        correctly handled inside _onchange_product_id()
        """
        rma_operation = self.env["rma.operation"].search([], limit=1)
        self.assertTrue(rma_operation)

        # Case of product template
        self.rma_customer_id.rma_line_ids.mapped("product_id").sudo().write(
            {"rma_customer_operation_id": rma_operation.id}
        )
        for line in self.rma_customer_id.rma_line_ids:
            data = {"product_id": line.product_id.id}
            new_line = self.rma_line.new(data)
            self.assertFalse(new_line.operation_id)
            self.assertTrue(new_line.product_id.rma_customer_operation_id)
            self.assertTrue(new_line.product_id.categ_id.rma_customer_operation_id)
            new_line._onchange_product_id()
            self.assertEqual(new_line.operation_id, rma_operation)

        # Case of product category
        self.rma_customer_id.rma_line_ids.mapped("product_id").sudo().write(
            {"rma_customer_operation_id": False}
        )
        self.rma_customer_id.rma_line_ids.mapped("product_id.categ_id").sudo().write(
            {"rma_customer_operation_id": rma_operation.id}
        )

        for line in self.rma_customer_id.rma_line_ids:
            data = {"product_id": line.product_id.id}
            new_line = self.rma_line.new(data)
            self.assertFalse(new_line.operation_id)
            self.assertFalse(new_line.product_id.rma_customer_operation_id)
            self.assertTrue(new_line.product_id.categ_id.rma_customer_operation_id)
            new_line._onchange_product_id()
            self.assertEqual(new_line.operation_id, rma_operation)

    def test_06_warehouse_mismatch(self):
        """Mismatch between operation warehouse and stock rule warehouse is raised.

        * Create a second warehouse that is resupplied from the main warehouse
        * Update an RMA to receive into the second warehouse
        * When creating pickings, it is raised that the rules from the RMA
        * config are not used.
        """
        wh2 = self.env["stock.warehouse"].create(
            {
                "name": "Shop.",
                "code": "SHP",
            }
        )
        wh2.resupply_wh_ids = self.env.ref("stock.warehouse0")
        wh2.rma_in_this_wh = True
        wh2.lot_rma_id = self.env["stock.location"].create(
            {
                "name": "WH2 RMA",
                "usage": "internal",
                "location_id": wh2.lot_stock_id.id,
            }
        )
        rma = self.rma_customer_id.copy()
        rma.rma_line_ids = self.rma_customer_id.rma_line_ids[0].copy()
        rma.rma_line_ids.product_id.sudo().route_ids += wh2.resupply_route_ids
        rma_form = Form(rma)
        rma_form.in_warehouse_id = wh2
        rma_form.save()
        rma.rma_line_ids.action_rma_approve()
        wizard = self.rma_make_picking.with_context(
            active_ids=rma.rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        with self.assertRaisesRegex(UserError, "No rule found"):
            wizard._create_picking()

    def test_07_no_zero_qty_moves(self):
        rma_lines = self.rma_customer_id.rma_line_ids
        rma_lines.write({"receipt_policy": "delivered"})
        self.assertEqual(sum(rma_lines.mapped("qty_to_receive")), 0)
        wizard = self.rma_make_picking.with_context(
            active_ids=rma_lines.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        with self.assertRaisesRegex(ValidationError, "No quantity to transfer"):
            wizard._create_picking()

    def test_08_supplier_rma_single_line(self):
        rma_line_id = self.rma_supplier_id.rma_line_ids[0].id
        wizard = self.rma_make_picking.with_context(
            active_ids=[rma_line_id],
            active_model="rma.order.line",
            picking_type="outgoing",
            active_id=2,
        ).create({})
        wizard._create_picking()
        picking = self.rma_supplier_id.rma_line_ids[0]._get_out_pickings()
        partner = picking.partner_id
        self.assertTrue(partner, "Partner is not defined or False")
        moves = picking.move_ids
        self.assertEqual(len(moves), 1, "Incorrect number of moves created")

    def test_09_rma_state(self):
        rma = self.rma_customer_id
        self.assertEqual(rma.state, "approved")
        rma.rma_line_ids.action_rma_draft()
        self.assertEqual(rma.state, "draft")
        rma.action_rma_approve()
        self.assertEqual(
            rma.rma_line_ids.mapped("state"), ["approved", "approved", "approved"]
        )

    def test_rma_group_state_waiting_approval(self):
        rma = self.rma_customer_id
        rma.rma_line_ids.action_rma_draft()
        self.product_1.categ_id.rma_approval_policy = "two_step"
        rma.action_rma_to_approve()
        self.assertEqual(set(rma.rma_line_ids.mapped("state")), {"to_approve"})
        self.assertEqual(rma.state, "to_approve")
        rma.rma_line_ids[0].action_rma_approve()
        self.assertEqual(rma.state, "to_approve")
        rma.action_rma_approve()
        self.assertEqual(rma.state, "approved")

    def test_rma_group_state_canceled(self):
        rma = self.rma_customer_id
        rma.rma_line_ids[0].action_rma_cancel()
        self.assertEqual(rma.state, "approved")
        rma.action_rma_cancel()
        self.assertEqual(rma.state, "cancel")

    def _create_dropship_supplier_line(self):
        customer_line = self.rma_droship_id.rma_line_ids.filtered(
            lambda line: line.product_id == self.product_1
        )
        customer_line.operation_id = self.rma_ds_replace_op_id
        customer_line._onchange_operation_id()
        wizard = self.make_supplier_rma.with_context(
            active_ids=customer_line.ids,
            active_model="rma.order.line",
            active_id=customer_line.id,
        ).create({})
        wizard.make_supplier_rma()
        return customer_line, customer_line.supplier_rma_line_ids

    def test_dropship_canceled_supplier_rma(self):
        customer_line, supplier_line = self._create_dropship_supplier_line()
        self.assertEqual(customer_line.qty_in_supplier_rma, 3)
        self.assertEqual(customer_line.qty_to_supplier_rma, 0)
        supplier_line.action_rma_cancel()
        self.assertEqual(customer_line.qty_in_supplier_rma, 0)
        self.assertEqual(customer_line.qty_to_supplier_rma, 3)

    def test_dropship_supplier_to_customer_quantities(self):
        _customer_line, supplier_line = self._create_dropship_supplier_line()
        self.assertTrue(supplier_line.supplier_to_customer)
        supplier_line.action_rma_approve()
        self.assertEqual(supplier_line.qty_to_deliver, 3)
        pickings = self._deliver_rma(supplier_line)
        self.assertEqual(pickings.move_ids.location_id.usage, "supplier")
        self.assertEqual(pickings.move_ids.location_dest_id.usage, "customer")
        self.assertEqual(supplier_line.qty_delivered, 3)
        self.assertEqual(supplier_line.qty_outgoing, 0)
        self.assertEqual(supplier_line.qty_to_deliver, 0)

    def test_10_rma_cancel_line(self):
        # configure a new rule to make reception and expedition in 2 steps
        self._configure_2_steps_incoming_outgoing()
        # Generate expedition for the rma group
        self.rma_customer_id.rma_line_ids.action_rma_to_approve()
        self.rma_customer_id.rma_line_ids.operation_id = self.rma_cust_replace_op_2sc_id
        wizard = self.rma_make_picking.with_context(
            active_ids=self.rma_customer_id.rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        wizard._create_picking()
        # cancel first line and check it cancel the dest moves, but leave the picking
        # ongoing for the 2 other lines
        first_rma_line = self.rma_customer_id.rma_line_ids[0]
        second_rma_line = self.rma_customer_id.rma_line_ids[1]
        first_line_in_move = first_rma_line.move_ids.filtered(
            lambda m: m.location_dest_id == self.wh.wh_input_stock_loc_id
        )
        first_line_in_dest_move = first_line_in_move.move_dest_ids
        reception_picking = first_line_in_move.picking_id
        self.assertEqual(first_line_in_dest_move.state, "waiting")
        first_rma_line.action_rma_cancel()
        self.assertEqual(first_line_in_dest_move.state, "cancel")
        self.assertEqual(first_line_in_move.state, "cancel")
        self.assertEqual(reception_picking.state, "assigned")
        second_line_in_move = second_rma_line.move_ids.filtered(
            lambda m: m.location_dest_id == self.wh.wh_input_stock_loc_id
        )
        self.assertEqual(second_line_in_move.state, "assigned")

        # generate 2 step expedition for the 2 remaining lines
        wizard = self.rma_make_picking.with_context(
            active_ids=self.rma_customer_id.rma_line_ids.filtered(
                lambda rol: rol.state != "canceled"
            ).ids,
            active_model="rma.order.line",
            picking_type="outgoing",
            active_id=1,
        ).create({})
        for line in wizard.item_ids:
            line.qty_to_deliver = line.product_qty
        wizard._create_picking()
        # cancel first line, check both chained move are canceled
        second_rma_out_move = second_rma_line.move_ids.filtered(
            lambda m: m.procure_method == "make_to_order"
        )
        second_rma_out_move_orig = second_rma_out_move.move_orig_ids
        self.assertTrue(second_rma_out_move_orig)
        self.assertEqual(second_rma_out_move.state, "waiting")
        second_rma_line.action_rma_cancel()
        self.assertEqual(second_rma_out_move.state, "cancel")
        self.assertEqual(second_rma_out_move_orig.state, "cancel")
        # check picking is not canceled because third line has not been yet.
        self.assertEqual(second_rma_out_move.picking_id.state, "waiting")

    def test_11_customer_rma_multi_step(self):
        """
        Receive a product and then return it using a multi-step route.
        """
        # Alter the customer RMA route to make it multi-step
        cust_in_pull_rule = self.customer_route.rule_ids.filtered(
            lambda r: r.location_dest_id == self.stock_rma_location
        )
        cust_in_pull_rule.location_dest_id = self.input_location
        cust_out_pull_rule = self.customer_route.rule_ids.filtered(
            lambda r: r.location_src_id == self.env.ref("rma.location_rma")
        )
        cust_out_pull_rule.location_src_id = self.output_location
        cust_out_pull_rule.procure_method = "make_to_order"
        self.env["stock.rule"].create(
            {
                "name": "RMA->Output",
                "action": "pull",
                "warehouse_id": self.wh.id,
                "location_src_id": self.env.ref("rma.location_rma").id,
                "location_dest_id": self.output_location.id,
                "procure_method": "make_to_stock",
                "route_id": self.customer_route.id,
                "picking_type_id": self.env.ref("stock.picking_type_internal").id,
            }
        )
        self.env["stock.rule"].create(
            {
                "name": "Output->RMA",
                "action": "pull",
                "warehouse_id": self.wh.id,
                "location_src_id": self.input_location.id,
                "location_dest_id": self.env.ref("rma.location_rma").id,
                "procure_method": "make_to_order",
                "route_id": self.customer_route.id,
                "picking_type_id": self.env.ref("stock.picking_type_internal").id,
            }
        )
        # Set a standard price on the products
        self.product_1.standard_price = 10
        self._create_inventory(
            self.product_1, 20.0, self.env.ref("stock.stock_location_customers")
        )
        products2move = [
            (self.product_1, 3),
        ]
        self.product_1.categ_id.rma_customer_operation_id = self.rma_cust_replace_op_id
        rma_customer_id = self._create_rma_from_move(
            products2move,
            "customer",
            self.partner_id,
            dropship=False,
        )
        rma = rma_customer_id.rma_line_ids
        rma.action_rma_to_approve()
        self.assertEqual(rma.qty_to_receive, 3)
        self.assertEqual(rma.qty_received, 0)
        self._receive_rma(rma)
        self.assertEqual(len(rma.move_ids), 2)
        self.assertEqual(rma.qty_to_receive, 0)
        self.assertEqual(rma.qty_received, 3)
        self.assertEqual(rma.qty_to_deliver, 3)
        self._deliver_rma(rma)
        self.assertEqual(rma.qty_to_deliver, 0)
        self.assertEqual(rma.qty_delivered, 3)
        self.assertEqual(len(rma.move_ids), 4)

    def test_12_supplier_rma_single_line(self):
        rma_line_id = self.rma_supplier_id.rma_line_ids[0].id
        wizard = self.rma_make_picking.with_context(
            active_ids=[rma_line_id],
            active_model="rma.order.line",
            picking_type="outgoing",
            active_id=2,
        ).create({})
        wizard._create_picking()
        picking = self.rma_supplier_id.rma_line_ids[0]._get_out_pickings()
        partner = picking.partner_id
        self.assertTrue(partner, "Partner is not defined or False")
        moves = picking.move_ids
        self.assertEqual(len(moves), 1, "Incorrect number of moves created")

    def test_13_customer_rma_tracking_lot(self):
        lot = self.lot_obj.create(
            {
                "product_id": self.product_1_lot.id,
            }
        )
        origin_package = self.package_obj.create({})
        destination_package = self.package_obj.create({})
        products2move = [
            (self.product_1_lot, 5, lot.id, origin_package.id, destination_package.id)
        ]
        rma_customer_id = self._create_rma_from_move(
            products2move,
            "customer",
            self.partner_id,
            dropship=False,
        )
        rma = rma_customer_id.rma_line_ids
        rma.action_rma_to_approve()
        wizard = self.rma_make_picking.with_context(
            active_ids=rma.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=rma.ids[0],
        ).create({})
        wizard.action_create_picking()
        res = rma.action_view_in_shipments()
        self.assertTrue("res_id" in res, "Incorrect number of pickingscreated")
        picking = self.env["stock.picking"].browse(res["res_id"])
        self.assertEqual(len(picking), 1, "Incorrect number of pickings created")
        moves = picking.move_ids
        self.assertEqual(
            destination_package,
            moves.mapped("move_line_ids.package_id"),
            "Should have same package assigned",
        )
        picking.action_assign()
        for mv in picking.move_ids:
            mv.quantity = mv.product_uom_qty
            mv.picked = True
        picking._action_done()
        wizard = self.rma_make_picking.with_context(
            active_id=rma.ids[0],
            active_ids=rma.ids,
            active_model="rma.order.line",
            picking_type="outgoing",
        ).create({})
        wizard.action_create_picking()
        res = rma.action_view_out_shipments()
        picking = self.env["stock.picking"].browse(res["res_id"])
        picking.action_assign()
        for mv in picking.move_ids:
            mv.quantity = mv.product_uom_qty
            mv.picked = True
        picking._action_done()
        self.assertEqual(picking.state, "done", "Final picking should has done state")

    def test_14_customer_rma_tracking_serial(self):
        lot = self.lot_obj.create(
            {
                "product_id": self.product_1_serial.id,
            }
        )
        origin_package = self.package_obj.create({})
        destination_package = self.package_obj.create({})
        products2move = [
            (
                self.product_1_serial,
                1,
                lot.id,
                origin_package.id,
                destination_package.id,
            )
        ]
        rma_customer_id = self._create_rma_from_move(
            products2move,
            "customer",
            self.partner_id,
            dropship=False,
        )
        rma = rma_customer_id.rma_line_ids
        rma.action_rma_to_approve()
        wizard = self.rma_make_picking.with_context(
            active_ids=rma.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=rma.ids[0],
        ).create({})
        wizard.action_create_picking()
        res = rma.action_view_in_shipments()
        self.assertTrue("res_id" in res, "Incorrect number of pickingscreated")
        picking = self.env["stock.picking"].browse(res["res_id"])
        self.assertEqual(len(picking), 1, "Incorrect number of pickings created")
        moves = picking.move_ids
        self.assertEqual(
            destination_package,
            moves.mapped("move_line_ids.package_id"),
            "Should have same package assigned",
        )
        picking.action_assign()
        for mv in picking.move_ids:
            mv.quantity = mv.product_uom_qty
            mv.picked = True
        picking._action_done()
        wizard = self.rma_make_picking.with_context(
            active_id=rma.ids[0],
            active_ids=rma.ids,
            active_model="rma.order.line",
            picking_type="outgoing",
        ).create({})
        wizard.action_create_picking()
        res = rma.action_view_out_shipments()
        picking = self.env["stock.picking"].browse(res["res_id"])
        picking.action_assign()
        for mv in picking.move_ids:
            mv.quantity = mv.product_uom_qty
            mv.picked = True
        picking._action_done()
        self.assertEqual(picking.state, "done", "Final picking should has done state")

    def test_15_move_reserving_correct_lot(self):
        lot1 = self.lot_obj.create(
            {
                "product_id": self.product_1_serial.id,
                "name": "LOT1",
            }
        )
        lot2 = self.lot_obj.create(
            {
                "product_id": self.product_1_serial.id,
                "name": "LOT2",
            }
        )

        products2move = [
            (
                self.product_1_serial,
                1,
                lot1.id,
            )
        ]
        rma_supplier_id = self._create_rma_from_move(
            products2move,
            "supplier",
            self.partner_id,
            dropship=False,
        )
        rma = rma_supplier_id.rma_line_ids
        rma.action_rma_to_approve()
        quant_lot1 = self.env["stock.quant"].search(
            [
                ("product_id", "=", self.product_1_serial.id),
                ("lot_id", "=", lot1.id),
                ("location_id", "=", self.stock_rma_location.id),
            ]
        )
        quant_lot1.quantity = 0
        quant_lot2 = self.env["stock.quant"].search(
            [
                ("product_id", "=", self.product_1_serial.id),
                ("lot_id", "=", lot2.id),
                ("location_id", "=", self.stock_rma_location.id),
            ]
        )
        quant_lot2.quantity = 0
        wizard = self.rma_make_picking.with_context(
            active_ids=rma.ids,
            active_model="rma.order.line",
            picking_type="outgoing",
            active_id=rma.ids[0],
        ).create({})
        wizard.action_create_picking()
        res = rma.action_view_out_shipments()
        self.assertTrue("res_id" in res, "Incorrect number of pickingscreated")
        picking = self.env["stock.picking"].browse(res["res_id"])
        self.assertEqual(len(picking), 1, "Incorrect number of pickings created")
        moves = picking.move_ids
        self.assertFalse(
            moves.move_line_ids,
            "There should not be any move_line created (no quantity to reserve).",
        )
        picking.action_assign()
        self.assertFalse(
            moves.move_line_ids,
            "There should not be any move_line created (no quantity to reserve).",
        )
        quant_lot2.quantity = 1
        picking.action_assign()
        self.assertFalse(
            moves.move_line_ids,
            "There should not be any move_line created "
            "(no quantity to reserve for the lot of the rma).",
        )
        quant_lot1.quantity = 1
        picking.action_assign()
        self.assertTrue(moves.move_line_ids)
        self.assertEqual(moves.move_line_ids.lot_id, lot1)
        for mv in picking.move_ids.move_line_ids:
            mv.quantity = 1
            mv.picked = True
        picking._action_done()
        self.assertEqual(picking.state, "done", "Final picking should has done state")

    def test_16_rma_received_shipped_quantities_multiple_step(self):
        # configure a new rule to make reception and expedition in 2 steps
        self._configure_2_steps_incoming_outgoing()
        rma_customer = self._create_rma_from_move(
            [(self.product_1, 3)],
            "customer",
            self.partner_id,
            dropship=False,
        )
        rma_customer.rma_line_ids.operation_id = self.rma_cust_replace_op_2sc_id
        rma_customer.rma_line_ids.action_rma_to_approve()
        # Generate reception for the rma group and check incoming quantities
        rma_line = rma_customer.rma_line_ids
        wizard = self.rma_make_picking.with_context(
            active_ids=rma_customer.rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        wizard._create_picking()
        in_pickings = rma_line._get_in_pickings()
        first_in_picking = in_pickings.filtered(lambda p: p.state == "assigned")
        self.assertEqual(rma_line.qty_incoming, 3.0)
        self.assertEqual(rma_line.qty_received, 0.0)
        for mv in first_in_picking.move_ids:
            mv.quantity = mv.product_qty
            mv.picked = True
        first_in_picking._action_done()
        # Until all the incoming moves are completed,
        # we do not assume the reception is done.
        self.assertEqual(rma_line.qty_incoming, 3.0)
        self.assertEqual(rma_line.qty_received, 0.0)
        second_picking = in_pickings - first_in_picking
        for mv in second_picking.move_ids:
            mv.quantity = mv.product_qty
            mv.picked = True
        second_picking._action_done()
        self.assertEqual(rma_line.qty_incoming, 0.0)
        self.assertEqual(rma_line.qty_received, 3.0)

        # generate 2 step expedition and check quantities
        wizard = self.rma_make_picking.with_context(
            active_ids=rma_line.ids,
            active_model="rma.order.line",
            picking_type="outgoing",
            active_id=1,
        ).create({})
        wizard.with_context(test=True)._create_picking()
        out_picking = rma_line._get_out_pickings()
        self.assertEqual(rma_line.qty_outgoing, 3.0)
        self.assertEqual(rma_line.qty_delivered, 0.0)
        for mv in out_picking.move_ids:
            mv.quantity = mv.product_qty
            mv.picked = True
        out_picking._action_done()
        self.assertEqual(rma_line.qty_outgoing, 0.0)
        self.assertEqual(rma_line.qty_delivered, 3.0)

    def test_17_rma_received_shipped_quantities_multiple_step_new_flow(self):
        # configure a new rule to make reception and expedition in
        # 2 steps with new flow of Odoo 18
        # This flow create 2nd picking only after 1st picking is done
        rma_route = self.env.ref("rma.route_rma_customer")
        rma_route_2steps_new = rma_route.copy(
            {"name": "RMA Customer 2 Steps (new flow test)", "rule_ids": False}
        )
        rma_cust_replace_op_2sc_new_id = self.rma_cust_replace_op_id.copy(
            {
                "name": "Replace After Receive 2 Steps (new flow test)",
                "code": "RPL-C-2C",
                "in_route_id": rma_route_2steps_new.id,
            }
        )
        op_type_cust_to_input = self.op_type_cust_to_rma.copy(
            {"default_location_dest_id": self.wh.wh_input_stock_loc_id.id}
        )
        self.second_step_incoming_rule = self.env["stock.rule"].create(
            {
                "name": "Customer => input",
                "action": "pull",
                "picking_type_id": op_type_cust_to_input.id,
                "location_src_id": self.customer_location.id,
                "location_dest_id": self.rma_location.id,
                "procure_method": "make_to_stock",
                "route_id": rma_route_2steps_new.id,
                "warehouse_id": self.wh.id,
                "company_id": self.wh.company_id.id,
                "sequence": 0,
            }
        )
        self.second_step_outgoing_rule = self.env["stock.rule"].create(
            {
                "name": "input => rma",
                "action": "push",
                "picking_type_id": self.op_type_cust_to_rma.id,
                "location_src_id": self.wh.wh_input_stock_loc_id.id,
                "location_dest_id": self.rma_location.id,
                "procure_method": "make_to_stock",
                "route_id": rma_route_2steps_new.id,
                "warehouse_id": self.wh.id,
                "company_id": self.wh.company_id.id,
                "sequence": 1,
            }
        )

        rma_customer = self._create_rma_from_move(
            [(self.product_1, 3)],
            "customer",
            self.partner_id,
            dropship=False,
        )
        rma_customer.rma_line_ids.operation_id = rma_cust_replace_op_2sc_new_id
        rma_customer.rma_line_ids.action_rma_to_approve()
        # Generate reception for the rma group and check incoming quantities
        rma_line = rma_customer.rma_line_ids
        wizard = self.rma_make_picking.with_context(
            active_ids=rma_customer.rma_line_ids.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        wizard._create_picking()
        first_in_picking = rma_line._get_in_pickings()
        self.assertEqual(rma_line.qty_incoming, 3.0)
        self.assertEqual(rma_line.qty_received, 0.0)
        for mv in first_in_picking.move_ids:
            mv.quantity = mv.product_qty
            mv.picked = True
        first_in_picking._action_done()
        # Until all the incoming moves are completed,
        # we do not assume the reception is done.
        self.assertEqual(rma_line.qty_incoming, 3.0)
        self.assertEqual(rma_line.qty_received, 0.0)
        second_picking = first_in_picking._get_next_transfers()
        for mv in second_picking.move_ids:
            mv.quantity = mv.product_qty
            mv.picked = True
        second_picking._action_done()
        self.assertEqual(rma_line.qty_incoming, 0.0)
        self.assertEqual(rma_line.qty_received, 3.0)

        # generate 2 step expedition and check quantities
        wizard = self.rma_make_picking.with_context(
            active_ids=rma_line.ids,
            active_model="rma.order.line",
            picking_type="outgoing",
            active_id=1,
        ).create({})
        wizard.with_context(test=True)._create_picking()
        out_picking = rma_line._get_out_pickings()
        self.assertEqual(rma_line.qty_outgoing, 3.0)
        self.assertEqual(rma_line.qty_delivered, 0.0)
        for mv in out_picking.move_ids:
            mv.quantity = mv.product_qty
            mv.picked = True
        out_picking._action_done()
        self.assertEqual(rma_line.qty_outgoing, 0.0)
        self.assertEqual(rma_line.qty_delivered, 3.0)

    def test_18_custom_supplier_location(self):
        # Test we can use custom supplier locations
        supplier_loc = self.env["stock.location"].create(
            {
                "name": "Supplier Location",
                "usage": "supplier",
            }
        )
        custom_rma_supplier_route = self.env["stock.route"].create(
            {
                "name": "RMA Supplier Custom",
                "product_selectable": True,
                "company_id": False,
                "rma_selectable": True,
            }
        )
        picking_type_to_sub = self.env["stock.picking.type"].create(
            {
                "name": "RMA to custom",
                "code": "internal",
                "warehouse_id": self.wh.id,
                "sequence_code": "RMA-CUST",
                "default_location_src_id": self.stock_rma_location.id,
                "default_location_dest_id": supplier_loc.id,
            }
        )
        picking_type_from_sub = self.env["stock.picking.type"].create(
            {
                "name": "custom to RMA",
                "code": "internal",
                "warehouse_id": self.wh.id,
                "sequence_code": "CUST-RMA",
                "default_location_src_id": supplier_loc.id,
                "default_location_dest_id": self.stock_rma_location.id,
            }
        )
        self.env["stock.rule"].create(
            {
                "name": "RMA to custom",
                "route_id": custom_rma_supplier_route.id,
                "action": "pull",
                "picking_type_id": picking_type_to_sub.id,
                "location_src_id": self.stock_rma_location.id,
                "location_dest_id": supplier_loc.id,
                "procure_method": "make_to_stock",
            }
        )
        self.env["stock.rule"].create(
            {
                "name": "custom to RMA",
                "route_id": custom_rma_supplier_route.id,
                "action": "pull",
                "picking_type_id": picking_type_from_sub.id,
                "location_src_id": supplier_loc.id,
                "location_dest_id": self.stock_rma_location.id,
                "procure_method": "make_to_stock",
            }
        )
        products2move = [
            (self.product_1, 1),
        ]
        rma_supplier_id = self._create_rma_from_move(
            products2move,
            "supplier",
            self.partner_id,
            dropship=False,
        )
        rma = rma_supplier_id.rma_line_ids
        rma.out_route_id = custom_rma_supplier_route
        rma.location_supplier_id = supplier_loc
        rma.action_rma_to_approve()
        self._deliver_rma(rma)
        res = rma.action_view_out_shipments()
        picking = self.env["stock.picking"].browse(res["res_id"])
        self.assertEqual(picking.location_dest_id, supplier_loc)

    def test_19_customer_rma_reception_links_its_delivery(self):
        """The reception carries the delivery it brings the goods back from."""
        lines = self.rma_customer_id.rma_line_ids
        lines.filtered(lambda x: x.state == "draft").action_rma_to_approve()
        wizard = self.rma_make_picking.with_context(
            active_ids=lines.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        wizard._create_picking()
        incoming = lines.mapped("move_ids").filtered(
            lambda m: m.location_id.usage == "customer"
        )
        self.assertTrue(incoming)
        for move in incoming:
            self.assertTrue(move.rma_line_id.reference_move_id)
            self.assertEqual(
                move.origin_returned_move_id, move.rma_line_id.reference_move_id
            )
        line = lines[0]
        move_vals = {"location_id": incoming[0].location_id.id}
        self.assertTrue(line._get_return_origin_move(move_vals))
        line.operation_id.sudo().customer_owned = True
        self.assertFalse(line._get_return_origin_move(move_vals))
        line.operation_id.sudo().customer_owned = False
        line.product_id = self.product_2
        self.assertFalse(line._get_return_origin_move(move_vals))

    def test_20_customer_owned_reception_keeps_its_owner(self):
        """Goods received for repair stay the customer's, so they are not valued."""
        lines = self.rma_customer_id.rma_line_ids
        lines.operation_id.sudo().customer_owned = True
        lines.filtered(lambda x: x.state == "draft").action_rma_to_approve()
        wizard = self.rma_make_picking.with_context(
            active_ids=lines.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        wizard._create_picking()
        picking = self.env["stock.picking"].browse(
            lines.action_view_in_shipments()["res_id"]
        )
        owner = lines[0].partner_id.commercial_partner_id
        self.assertEqual(picking.owner_id, owner)
        self.assertFalse(picking.move_ids.origin_returned_move_id)
        picking.action_assign()
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
            move.picked = True
        picking._action_done()
        self.assertTrue(picking.move_line_ids)
        for move_line in picking.move_line_ids:
            self.assertEqual(move_line.owner_id, owner)
        quants = self.env["stock.quant"].search(
            [
                ("product_id", "in", picking.move_ids.product_id.ids),
                ("location_id", "in", picking.move_ids.location_dest_id.ids),
                ("quantity", ">", 0),
            ]
        )
        self.assertTrue(quants)
        self.assertEqual(quants.owner_id, owner)

    def test_21_customer_owned_and_regular_lines_get_separate_receipts(self):
        """Each receipt has a single owner, so lines never share one across owners."""
        lines = self.rma_customer_id.rma_line_ids
        self.assertGreater(len(lines), 1)
        owned_operation = lines[0].operation_id.sudo().copy({"customer_owned": True})
        lines[0].operation_id = owned_operation
        lines.filtered(lambda x: x.state == "draft").action_rma_to_approve()
        wizard = self.rma_make_picking.with_context(
            active_ids=lines.ids,
            active_model="rma.order.line",
            picking_type="incoming",
            active_id=1,
        ).create({})
        wizard._create_picking()
        pickings = (
            lines.mapped("move_ids")
            .filtered(lambda m: m.location_id.usage == "customer")
            .picking_id
        )
        self.assertEqual(len(pickings), 2)
        owner = lines[0].partner_id.commercial_partner_id
        owned = pickings.filtered(lambda p: p.owner_id)
        self.assertEqual(owned.owner_id, owner)
        self.assertEqual(owned.move_ids.rma_line_id, lines[0])
        self.assertFalse((pickings - owned).owner_id)

    def test_22_chained_move_without_rma(self):
        """A chained move that is not from an RMA is procured as usual."""
        picking = self._create_picking(self.partner_id, self.wh.out_type_id)
        move = self.env["stock.move"].create(
            self._prepare_move(
                self.product_1, 1, self.stock_location, self.customer_location, picking
            )
        )
        values = move._prepare_procurement_values()
        self.assertFalse(values["rma_line_id"])
        move_values = self.customer_out_rule._get_stock_move_values(
            self.product_1,
            1,
            self.product_1.uom_id,
            self.customer_location,
            "Chained move",
            "Chained move",
            self.company,
            values,
        )
        self.assertNotIn("rma_line_id", move_values)

    def test_23_add_untracked_stock_move(self):
        """The wizard adds a line for a move of a product without tracking."""
        move = self.rma_customer_id.rma_line_ids.reference_move_id[:1]
        self.assertFalse(move.product_id.tracking)
        rma = self.rma.create({"partner_id": self.partner_id.id})
        wizard = self.rma_add_stock_move.with_context(
            active_ids=rma.ids, active_model="rma.order", customer=True
        ).create({"move_ids": [(6, 0, move.ids)]})
        wizard.add_lines()
        self.assertEqual(rma.rma_line_ids.reference_move_id, move)
        self.assertEqual(rma.rma_line_ids.product_id, move.product_id)

    def _deliver_a_dozen(self, product, qty, lot=False):
        self._create_inventory(product, qty * 12, self.stock_location, lot and lot.id)
        picking = self._create_picking(self.partner_id, self.wh.out_type_id)
        picking.location_dest_id = self.customer_location
        vals = self._prepare_move(
            product, qty, self.stock_location, self.customer_location, picking
        )
        vals["uom_id"] = self.env.ref("uom.product_uom_dozen").id
        move = self.env["stock.move"].create(vals)
        self._do_picking(picking)
        self.assertEqual(move.state, "done")
        self.assertEqual(move.quantity_product_uom, qty * 12)
        return move

    def _add_stock_move(self, move, lots=False):
        rma = self.rma.create({"partner_id": self.partner_id.id})
        self.rma_add_stock_move.with_context(
            active_ids=rma.ids, active_model="rma.order", customer=True
        ).create(
            {
                "move_ids": [(6, 0, move.ids)],
                "lot_ids": [(6, 0, lots and lots.ids or [])],
            }
        ).add_lines()
        rma.rma_line_ids.action_rma_to_approve()
        return rma.rma_line_ids

    def test_24_other_uom(self):
        """The line keeps the unit of its origin, and so do its transfers."""
        dozen = self.env.ref("uom.product_uom_dozen")
        line = self._add_stock_move(self._deliver_a_dozen(self.product_1, 2))
        self.assertEqual(line.uom_id, dozen)
        self.assertEqual(line.product_qty, 2)
        receipt = self._receive_rma(line)
        self.assertEqual(sum(receipt.move_ids.mapped("quantity_product_uom")), 24)
        self.assertEqual(line.qty_received, 2)
        self.assertEqual(line.qty_to_receive, 0)
        self.assertEqual(line.qty_to_deliver, 2)
        line.uom_id = self.uom_unit
        self.assertEqual(line._get_rma_move_qty("done", direction="in"), 24)

    def test_25_other_uom_from_form(self):
        """Selecting the origin move in the form keeps its unit."""
        self.env.user.group_ids += self.env.ref("uom.group_uom")
        move = self._deliver_a_dozen(self.product_1, 2)
        form = Form(
            self.rma_line.with_context(customer=1, default_type="customer"),
            view="rma.view_rma_line_form",
        )
        form.partner_id = self.partner_id
        form.reference_move_id = move
        self.assertEqual(form.uom_id, self.env.ref("uom.product_uom_dozen"))
        self.assertEqual(form.product_qty, 2)
        form.product_id = self.product_2
        self.assertEqual(form.uom_id, self.uom_unit)

    def test_26_other_uom_lot(self):
        """The quantity of a lot is given in the unit of the product."""
        lot = self.lot_obj.create({"product_id": self.product_1_lot.id})
        move = self._deliver_a_dozen(self.product_1_lot, 1, lot=lot)
        line = self._add_stock_move(move, lots=lot)
        self.assertEqual(line.uom_id, self.uom_unit)
        self.assertEqual(line.product_qty, 12)
        line.write({"uom_id": move.uom_id.id, "product_qty": 1})
        receipt = self._receive_rma(line)
        self.assertEqual(sum(receipt.move_ids.mapped("quantity_product_uom")), 12)
        self.assertEqual(line.qty_received, 1)
