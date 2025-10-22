from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional, Tuple

try:
    # Optional local .env support
    from dotenv import load_dotenv  # type: ignore
except Exception:  # pragma: no cover - optional dep handling
    load_dotenv = None  # type: ignore


@dataclass(frozen=True)
class Config:
    aws_region: str
    ddb_table_orders: str
    store_id: str
    store_lat: float
    store_lon: float
    store_radius_km: float
    poll_interval_seconds: int
    max_batch: int
    max_concurrent_orders: int
    oven_capacity: int
    base_prep_minutes: int
    delivery_min_per_km: float


def env_str(key: str, default: Optional[str] = None) -> str:
    value = os.getenv(key, default)
    if value is None or value == "":
        raise ValueError(f"Missing required env var: {key}")
    return value


def env_int(key: str, default: Optional[int] = None) -> int:
    raw = os.getenv(key)
    if raw is None or raw == "":
        if default is None:
            raise ValueError(f"Missing required env var: {key}")
        return int(default)
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid int for {key}: {raw}") from exc


def env_float(key: str, default: Optional[float] = None) -> float:
    raw = os.getenv(key)
    if raw is None or raw == "":
        if default is None:
            raise ValueError(f"Missing required env var: {key}")
        return float(default)
    try:
        return float(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid float for {key}: {raw}") from exc


def load_config() -> Config:
    """Load configuration from environment (and optional .env) and validate types."""
    if load_dotenv is not None:
        # Load a local .env if present for developer convenience
        load_dotenv(override=False)

    return Config(
        aws_region=env_str("AWS_REGION"),
        ddb_table_orders=env_str("DDB_TABLE_ORDERS"),
        store_id=env_str("STORE_ID"),
        store_lat=env_float("STORE_LAT"),
        store_lon=env_float("STORE_LON"),
        store_radius_km=env_float("STORE_RADIUS_KM"),
        poll_interval_seconds=env_int("POLL_INTERVAL_SECONDS"),
        max_batch=env_int("MAX_BATCH"),
        max_concurrent_orders=env_int("MAX_CONCURRENT_ORDERS"),
        oven_capacity=env_int("OVEN_CAPACITY"),
        base_prep_minutes=env_int("BASE_PREP_MINUTES"),
        delivery_min_per_km=env_float("DELIVERY_MIN_PER_KM"),
    )


def store_location(cfg: Config) -> Tuple[float, float]:
    """Return (lat, lon) for the store."""
    return (cfg.store_lat, cfg.store_lon)


