from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField(unique=True, verbose_name="correo electrónico")
    full_name = models.CharField(
        max_length=255, blank=True, verbose_name="nombre completo"
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name="fecha de creación"
    )
    updated_at = models.DateTimeField(
        auto_now=True, verbose_name="fecha de actualización"
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        ordering = ["username"]
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"

    def __str__(self):
        return self.full_name or self.username
