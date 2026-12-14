# -*- coding: utf-8 -*-
"""One non-cancelled OB visit task per shop / day / booker.

Cleans duplicate rows (keep best), then replaces the unique index that
included route_id so the same shop cannot appear twice on a booker's day
even across routes.
"""
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    # Keep the strongest task in each duplicate group; cancel the rest.
    # Priority: in_progress > completed > skipped > pending > other,
    # then prefer a linked visit, then oldest id.
    cr.execute(
        """
        WITH ranked AS (
            SELECT
                id,
                ROW_NUMBER() OVER (
                    PARTITION BY shop_id, scheduled_date, order_booker_id
                    ORDER BY
                        CASE state
                            WHEN 'in_progress' THEN 1
                            WHEN 'completed' THEN 2
                            WHEN 'skipped' THEN 3
                            WHEN 'pending' THEN 4
                            ELSE 5
                        END,
                        CASE WHEN visit_id IS NOT NULL THEN 0 ELSE 1 END,
                        id ASC
                ) AS rn
            FROM shahtaj_visit_task
            WHERE task_kind = 'order_booker'
              AND shop_id IS NOT NULL
              AND scheduled_date IS NOT NULL
              AND order_booker_id IS NOT NULL
              AND state IS DISTINCT FROM 'cancelled'
        )
        UPDATE shahtaj_visit_task AS t
           SET state = 'cancelled'
          FROM ranked AS r
         WHERE t.id = r.id
           AND r.rn > 1
        """
    )
    cancelled = cr.rowcount
    _logger.info(
        'shahtaj 19.0.1.1.245 cancelled %s duplicate OB visit task(s)',
        cancelled,
    )

    # Old unique included route_id (allowed same shop twice via two routes).
    cr.execute('DROP INDEX IF EXISTS shahtaj_visit_task_ob_shop_day_unique')

    # At most one non-cancelled OB task per shop + day + booker.
    cr.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS shahtaj_visit_task_ob_shop_day_unique
        ON shahtaj_visit_task (shop_id, scheduled_date, order_booker_id)
        WHERE task_kind = 'order_booker'
          AND state IS DISTINCT FROM 'cancelled'
        """
    )
    _logger.info(
        'shahtaj 19.0.1.1.245 installed unique index '
        'shahtaj_visit_task_ob_shop_day_unique (shop, date, booker)'
    )
