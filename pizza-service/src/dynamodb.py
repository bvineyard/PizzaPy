from __future__ import annotations

import logging
from typing import List, Dict

import boto3
from botocore.exceptions import BotoCoreError, ClientError


logger = logging.getLogger(__name__)


class OrdersRepo:
    """Minimal DynamoDB access for orders.

    NOTE: This is intentionally naive. We use Scan with filters which is
    inefficient at scale. Prefer a GSI (e.g., on status, store_id) and Query.
    """

    def __init__(self, table_name: str, region: str, store_id: str) -> None:
        self._ddb = boto3.resource("dynamodb", region_name=region)
        self._table = self._ddb.Table(table_name)
        self._store_id = store_id

    def get_new_orders(self, limit: int) -> List[Dict]:
        """Return up to 'limit' NEW orders for this store.

        Intentionally uses Scan with FilterExpression. Logs a warning.
        """
        from boto3.dynamodb.conditions import Attr

        try:
            logger.warning(
                "Using DynamoDB Scan for NEW orders; consider GSI + Query for production"
            )
            result: List[Dict] = []
            last_evaluated_key = None
            while len(result) < max(limit, 0):
                kwargs = {
                    "FilterExpression": Attr("status").eq("NEW") & Attr("store_id").eq(self._store_id),
                }
                if last_evaluated_key is not None:
                    kwargs["ExclusiveStartKey"] = last_evaluated_key
                resp = self._table.scan(**kwargs)  # type: ignore[no-untyped-call]
                items = resp.get("Items", [])
                for item in items:
                    result.append(item)
                    if len(result) >= limit:
                        break
                last_evaluated_key = resp.get("LastEvaluatedKey")
                if not last_evaluated_key or len(result) >= limit:
                    break
            return result
        except (BotoCoreError, ClientError) as exc:
            logger.error("Failed to scan for new orders: %s", exc)
            return []

    def update_order(self, order_id: str, updates: Dict) -> bool:
        """Update order attributes such as status, eta_minutes, reason.

        Returns True on success else False.
        """
        if not updates:
            return True
        try:
            expr_parts = []
            expr_attrs = {}
            names = {}
            for k, v in updates.items():
                names[f"#{k}"] = k
                expr_attrs[f":{k}"] = v
                expr_parts.append(f"#{k} = :{k}")
            update_expr = "SET " + ", ".join(expr_parts)
            self._table.update_item(
                Key={"store_id": self._store_id, "order_id": order_id},
                UpdateExpression=update_expr,
                ExpressionAttributeNames=names,
                ExpressionAttributeValues=expr_attrs,
            )
            return True
        except (BotoCoreError, ClientError) as exc:
            logger.error("Failed to update order %s: %s", order_id, exc)
            return False

    def count_wip(self) -> int:
        """Count naive WIP: orders with status in (NEW, ACCEPTED) for this store."""
        from boto3.dynamodb.conditions import Attr

        try:
            # Note: Naive Scan; would be better with a GSI or composite key strategy.
            resp = self._table.scan(
                FilterExpression=(
                    (Attr("status").eq("NEW") | Attr("status").eq("ACCEPTED"))
                    & Attr("store_id").eq(self._store_id)
                )
            )
            return int(len(resp.get("Items", [])))
        except (BotoCoreError, ClientError) as exc:
            logger.error("Failed to count WIP orders: %s", exc)
            return 0


