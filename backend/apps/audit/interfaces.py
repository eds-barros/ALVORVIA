"""Contrato público do módulo de auditoria para os demais módulos."""

from apps.audit.models import AuditEntry
from apps.audit.services import compute_changes, record

AuditAction = AuditEntry.Action
AuditOutcome = AuditEntry.Outcome

__all__ = ["AuditAction", "AuditOutcome", "compute_changes", "record"]
