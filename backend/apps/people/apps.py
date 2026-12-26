"""Configuração do app people."""

from django.apps import AppConfig


class PeopleConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.people"
    label = "people"
    verbose_name = "Pessoas"

    def ready(self) -> None:
        from apps.core.personal_data import register_personal_data
        from apps.people.personal_data import PeopleData

        register_personal_data(PeopleData())
