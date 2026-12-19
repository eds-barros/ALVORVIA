"""Models da fundação."""

from apps.core.models.base import ActiveManager, BaseModel, SoftDeleteModel, new_uuid
from apps.core.models.events import InboxRecord, OutboxEvent
from apps.core.models.integrations import IntegrationConfig

__all__ = [
    "ActiveManager",
    "BaseModel",
    "InboxRecord",
    "IntegrationConfig",
    "OutboxEvent",
    "SoftDeleteModel",
    "new_uuid",
]
