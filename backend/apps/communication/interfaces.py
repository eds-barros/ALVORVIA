"""Contrato público do módulo communication para os demais módulos."""

from __future__ import annotations

from apps.communication.models import Category
from apps.communication.services import Notice, notify

__all__ = ["Category", "Notice", "notify"]
