"""Inicialización de la configuración compartida del proyecto."""

from src.config.celery import app as celery_app

__all__ = ("celery_app",)
