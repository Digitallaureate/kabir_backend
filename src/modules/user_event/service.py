# src/modules/user_event/service.py
import logging

from ...database.collections import DatabaseCollections
from ...database.firebase import firebase_config

logger = logging.getLogger(__name__)


def get_linked_monument_ids(user_id: str) -> set[str]:
    try:
        result = (
            firebase_config.db.collection(DatabaseCollections.USER_EVENT)
            .where("user_id", "==", user_id)
            .stream()
        )
        return {d.to_dict().get("monument_id") for d in result}
    except Exception as exc:
        logger.warning("Failed to read user_event: %s", exc)
        return set()
