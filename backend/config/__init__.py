"""Configuração do projeto Django ALVORVIA."""

from config.celery import app as celery_app

__all__ = ("celery_app",)
