from __future__ import annotations

import math
from typing import List, Dict


def can_make_pizza(items: List[Dict], max_concurrent: int) -> bool:
    """Return True if the current order can be made within capacity."""
    total_qty = 0
    for it in items or []:
        try:
            total_qty += int(it.get("qty", 0))
        except (TypeError, ValueError):
            # Treat invalid qty as zero
            continue
    return total_qty <= max_concurrent


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers using the haversine formula."""
    R = 6371.0
    φ1 = math.radians(lat1)
    φ2 = math.radians(lat2)
    Δφ = math.radians(lat2 - lat1)
    Δλ = math.radians(lon2 - lon1)

    a = math.sin(Δφ / 2) ** 2 + math.cos(φ1) * math.cos(φ2) * math.sin(Δλ / 2) ** 2

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def in_delivery_range(
    customer_lat: float,
    customer_lon: float,
    store_lat: float,
    store_lon: float,
    radius_km: float,
) -> bool:
    """Return True if the customer's location is within the delivery radius."""
    distance = haversine_km(customer_lat, customer_lon, store_lat, store_lon)
    return distance <= radius_km


def estimate_eta_minutes(
    queue_depth: int,
    oven_capacity: int,
    base_prep_minutes: int,
    distance_km: float,
    delivery_min_per_km: float,
) -> int:
    """Estimate ETA (minutes) using a simple prep + delivery model.

    - prep_batches = ceil(max(queue_depth, 0) / max(oven_capacity, 1))
    - prep_time = prep_batches * base_prep_minutes
    - delivery_time = distance_km * delivery_min_per_km
    - return ceil(prep_time + delivery_time)
    """
    safe_queue = max(queue_depth, 0)
    safe_capacity = max(oven_capacity, 1)
    prep_batches = math.ceil(safe_queue / safe_capacity)
    prep_time = prep_batches * max(base_prep_minutes, 0)
    delivery_time = max(distance_km, 0.0) * max(delivery_min_per_km, 0.0)
    return int(math.ceil(prep_time + delivery_time))


