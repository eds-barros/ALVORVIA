"""Permissões do módulo audit (RF-AUD-004). A trilha contém dados pessoais: sensível."""

from apps.core.permissions_catalog import PermissionDef

PERMISSIONS = [
    PermissionDef("audit.entry.view", "Consultar a trilha de auditoria", is_sensitive=True),
    PermissionDef("audit.entry.export", "Exportar a trilha de auditoria (CSV)", is_sensitive=True),
]
