# -*- coding: utf-8 -*-
"""Remove synthetic Check-in rows for distributor portal / native direct orders.

Field Check-ins should only come from Order Booker / Delivery Man app GPS
(visit, DM job, walk-in, deliver). Portal-created shop orders belong on Live
Orders only.
"""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    # Explicit portal/backfill message.
    cr.execute("""
        DELETE FROM shahtaj_gps_attempt
         WHERE visit_id IS NULL
           AND dm_delivery_id IS NULL
           AND purpose = 'check_in'
           AND (
                message ILIKE '%without a field check-in%'
             OR message ILIKE '%distributor portal%'
           )
    """)
    deleted_msg = cr.rowcount

    # Any remaining visitless check_in linked to a shop SO with no visit.
    cr.execute("""
        DELETE FROM shahtaj_gps_attempt a
         USING sale_order so
         WHERE a.sale_order_id = so.id
           AND a.visit_id IS NULL
           AND a.dm_delivery_id IS NULL
           AND a.purpose = 'check_in'
           AND so.shahtaj_visit_id IS NULL
    """)
    deleted_so = cr.rowcount

    # Orphan visitless check_ins with no field link (not walk_in / deliver).
    cr.execute("""
        DELETE FROM shahtaj_gps_attempt
         WHERE visit_id IS NULL
           AND dm_delivery_id IS NULL
           AND purpose = 'check_in'
           AND COALESCE(sale_order_id, 0) = 0
           AND COALESCE(visit_task_id, 0) = 0
    """)
    deleted_orphan = cr.rowcount

    _logger.info(
        'shahtaj 19.0.1.1.242 removed portal check-ins: '
        'message=%s sale_order=%s orphan=%s',
        deleted_msg, deleted_so, deleted_orphan,
    )
