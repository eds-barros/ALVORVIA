"""Admin do schema public (uso restrito à equipe da plataforma)."""

from django.contrib import admin

from apps.platform.models import Domain, Module, Plan, Tenant


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("display_name", "slug", "schema_name", "status", "plan")
    list_filter = ("status", "plan")
    search_fields = ("display_name", "slug", "cnpj")
    readonly_fields = ("schema_name",)


admin.site.register(Domain)
admin.site.register(Module)
admin.site.register(Plan)
