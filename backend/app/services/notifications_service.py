import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


def send_order_notification(user_id: int, order_id: int):
    """Send order confirmation notification to user (background task)."""
    message = f"[BACKGROUND TASK]  order details sending to UserID:{user_id} for placing order and OrderID is {order_id} and payment done at {datetime.now(timezone.utc)}"
    logger.info(message, extra={"user_id": user_id, "order_id": order_id})