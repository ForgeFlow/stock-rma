# Copyright 2026 ForgeFlow S.L.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)


@openupgrade.migrate()
def migrate(env, version):
    """Repairs are controlled by picking types since v18.

    ``repair_location_id`` on the operation is replaced by
    ``repair_picking_type_id``: the picking type whose default product source
    location is the old repair location. Operations without a matching picking
    type are left empty, to be set manually: they are listed in the log, and the
    old location is kept in a legacy column.

    ``repair.order.under_warranty`` is the native stored field again instead of
    a related to the RMA line, so the stale values are refreshed from the line.

    Nothing is done when the old column does not exist: the data was already
    migrated, and the picking types and the warranty may have been edited since.
    """
    if not openupgrade.column_exists(env.cr, "rma_operation", "repair_location_id"):
        return
    openupgrade.copy_columns(
        env.cr, {"rma_operation": [("repair_location_id", None, None)]}
    )
    openupgrade.add_columns(
        env,
        [
            (
                "rma.operation",
                "repair_picking_type_id",
                "many2one",
                None,
                "rma_operation",
            )
        ],
    )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE rma_operation operation
        SET repair_picking_type_id = (
            SELECT picking_type.id FROM stock_picking_type picking_type
            WHERE picking_type.code = 'repair_operation'
            AND picking_type.default_product_location_src_id =
                operation.repair_location_id
            ORDER BY picking_type.id LIMIT 1
        )
        WHERE operation.repair_location_id IS NOT NULL
        AND operation.repair_picking_type_id IS NULL
        """,
    )
    env.cr.execute(
        """
        SELECT operation.id, operation.code, location.complete_name
        FROM rma_operation operation
        JOIN stock_location location ON location.id = operation.repair_location_id
        WHERE operation.repair_picking_type_id IS NULL
        ORDER BY operation.id
        """
    )
    for operation_id, code, location in env.cr.fetchall():
        _logger.warning(
            "RMA operation %s (id %s): no repair picking type takes the product from "
            "%s, set the repair picking type of the operation manually.",
            code,
            operation_id,
            location,
        )
    openupgrade.logged_query(
        env.cr,
        """
        UPDATE repair_order repair
        SET under_warranty = line.under_warranty
        FROM rma_order_line line
        WHERE repair.rma_line_id = line.id
        """,
    )
