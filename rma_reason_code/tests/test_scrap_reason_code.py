# Copyright 2024 ForgeFlow S.L. (https://www.forgeflow.com)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import new_test_user, tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestRmaReasonCode(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.env.company.id)], limit=1
        )
        cls.warehouse.rma_in_this_wh = True
        cls.product = cls.env["product.product"].create(
            {"name": "TEST Product", "is_storable": True}
        )
        cls.rma_line_1 = cls._create_rma_line("customer")
        cls.rma_line_2 = cls._create_rma_line("supplier")
        cls.env["rma.reason.code"].search([]).unlink()
        cls.reason_code_both, cls.reason_code_customer, cls.reason_code_supplier = (
            cls.env["rma.reason.code"].create(
                [
                    {"name": f"Test {rma_type}", "rma_type": rma_type}
                    for rma_type in ("both", "customer", "supplier")
                ]
            )
        )

    @classmethod
    def _create_rma_line(cls, rma_type):
        route = cls.env.ref(f"rma.route_rma_{rma_type}")
        operation = cls.env["rma.operation"].create(
            {
                "code": f"TEST {rma_type}",
                "name": f"Test {rma_type}",
                "type": rma_type,
                "receipt_policy": "ordered",
                "in_route_id": route.id,
                "out_route_id": route.id,
                "location_id": cls.warehouse.lot_rma_id.id,
                "in_warehouse_id": cls.warehouse.id,
                "out_warehouse_id": cls.warehouse.id,
            }
        )
        return cls.env["rma.order.line"].create(
            {
                "partner_id": cls.partner.id,
                "type": rma_type,
                "product_id": cls.product.id,
                "operation_id": operation.id,
                "in_warehouse_id": cls.warehouse.id,
                "out_warehouse_id": cls.warehouse.id,
                "location_id": cls.warehouse.lot_rma_id.id,
            }
        )

    def test_01_reason_code_customer(self):
        self.assertEqual(
            self.rma_line_1.allowed_reason_code_ids,
            self.reason_code_both + self.reason_code_customer,
        )
        with self.assertRaises(ValidationError):
            self.rma_line_1.reason_code_ids = self.reason_code_supplier
        self.rma_line_1.reason_code_ids = self.reason_code_customer

    def test_02_reason_code_supplier(self):
        self.assertEqual(
            self.rma_line_2.allowed_reason_code_ids,
            self.reason_code_both + self.reason_code_supplier,
        )
        with self.assertRaises(ValidationError):
            self.rma_line_2.reason_code_ids = self.reason_code_customer
        self.rma_line_2.reason_code_ids = self.reason_code_supplier

    def test_03_every_reason_code_is_checked(self):
        with self.assertRaisesRegex(ValidationError, "Test supplier"):
            self.rma_line_1.reason_code_ids = (
                self.reason_code_both + self.reason_code_supplier
            )

    def test_04_change_type(self):
        self.rma_line_1.reason_code_ids = self.reason_code_customer
        with self.assertRaises(ValidationError):
            self.rma_line_1.type = "supplier"

    def test_05_supplier_user(self):
        user = new_test_user(
            self.env, login="rma_supplier_user", groups="rma.group_rma_supplier_user"
        )
        self.rma_line_2.reason_code_ids = self.reason_code_both
        self.env.flush_all()
        self.env.invalidate_all()
        rma_line = self.rma_line_2.with_user(user)
        self.assertEqual(rma_line.reason_code_ids.mapped("name"), ["Test both"])
        rma_line.reason_code_ids += self.reason_code_supplier
        report = self.env["rma.reason.code.report"].with_user(user)
        self.env.flush_all()
        self.assertEqual(
            report.search([("rma_order_line_id", "=", rma_line.id)]).reason_code_id,
            self.reason_code_both + self.reason_code_supplier,
        )

    def test_06_report(self):
        self.rma_line_1.reason_code_ids = [
            Command.set((self.reason_code_both + self.reason_code_customer).ids)
        ]
        self.env.flush_all()
        report = self.env["rma.reason.code.report"].search(
            [("rma_order_line_id", "in", (self.rma_line_1 + self.rma_line_2).ids)]
        )
        self.assertEqual(
            report.reason_code_id, self.reason_code_both + self.reason_code_customer
        )
        self.assertEqual(set(report.mapped("rma_type")), {"customer"})
