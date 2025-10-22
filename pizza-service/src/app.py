from __future__ import annotations

import logging
import random
import signal
import sys
import time
from typing import List

from config import Config, load_config, store_location
from dynamodb import OrdersRepo
from rules import (
    can_make_pizza,
    estimate_eta_minutes,
    haversine_km,
    in_delivery_range,
)

HOOK_SIMPLE_BACKOFF = False

SHOULD_STOP = False


def _handle_sigterm(signum, frame):  # type: ignore[no-untyped-def]
    global SHOULD_STOP
    SHOULD_STOP = True


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def main() -> None:
    setup_logging()
    log = logging.getLogger("pizza.app")

    try:
        cfg: Config = load_config()
    except Exception as exc:
        logging.getLogger(__name__).error("Failed to load config: %s", exc)
        sys.exit(1)

    repo = OrdersRepo(cfg.ddb_table_orders, cfg.aws_region, cfg.store_id)
    log.info(
        "Starting poller for store=%s table=%s region=%s poll=%ss batch=%s",
        cfg.store_id,
        cfg.ddb_table_orders,
        cfg.aws_region,
        cfg.poll_interval_seconds,
        cfg.max_batch,
    )

    signal.signal(signal.SIGTERM, _handle_sigterm)

    empty_polls = 0
    warned_scan = False
    while True:
        if SHOULD_STOP:
            log.info("Received stop signal; exiting after current cycle")
            break

        log.info("Polling for new orders...")
        orders = repo.get_new_orders(cfg.max_batch)
        if not warned_scan:
            # The repo logs a warning; echo once at app level as well.
            log.warning("Naive scan used for new orders; consider GSI for scalability")
            warned_scan = True

        queue_depth = repo.count_wip()

        processed = 0
        accepted = 0
        rejected = 0

        store_lat, store_lon = store_location(cfg)
        for order in orders[: cfg.max_concurrent_orders]:
            processed += 1
            order_id = str(order.get("order_id"))
            items = order.get("items", []) or []
            customer_lat = float(order.get("customer_lat", 0.0))
            customer_lon = float(order.get("customer_lon", 0.0))

            if not can_make_pizza(items, cfg.max_concurrent_orders):
                ok = repo.update_order(order_id, {"status": "REJECTED", "reason": "over capacity"})
                rejected += 1
                if not ok:
                    log.error("Failed to update order %s to REJECTED", order_id)
                continue

            if not in_delivery_range(customer_lat, customer_lon, store_lat, store_lon, cfg.store_radius_km):
                ok = repo.update_order(order_id, {"status": "REJECTED", "reason": "out of range"})
                rejected += 1
                if not ok:
                    log.error("Failed to update order %s to REJECTED", order_id)
                continue

            dist_km = haversine_km(customer_lat, customer_lon, store_lat, store_lon)
            eta = estimate_eta_minutes(
                queue_depth=queue_depth,
                oven_capacity=cfg.oven_capacity,
                base_prep_minutes=cfg.base_prep_minutes,
                distance_km=dist_km,
                delivery_min_per_km=cfg.delivery_min_per_km,
            )
            ok = repo.update_order(order_id, {"status": "ACCEPTED", "eta_minutes": int(eta)})
            if ok:
                accepted += 1
            else:
                log.error("Failed to update order %s to ACCEPTED", order_id)

        log.info(
            "Cycle complete: polled=%s processed=%s accepted=%s rejected=%s queue_depth=%s",
            len(orders),
            processed,
            accepted,
            rejected,
            queue_depth,
        )

        # If stop requested during processing, exit now before sleeping
        if SHOULD_STOP:
            log.info("Stop requested; exiting after completed cycle")
            break

        # Backoff hook: simple linear increase on empty polls
        sleep_s = float(cfg.poll_interval_seconds)
        if HOOK_SIMPLE_BACKOFF:
            empty_polls = empty_polls + 1 if not orders else 0
            sleep_s = sleep_s * min(1 + empty_polls, 5)

        time.sleep(sleep_s + random.random() * 0.5)


if __name__ == "__main__":
    main()


