from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from src.apps.organizations.models import Organization, OrganizationMembership

ORGANIZATIONS = [
    {"name": "Andes Factor", "slug": "andes-factor"},
    {"name": "Boreal Finanzas", "slug": "boreal-finanzas"},
    {"name": "Cumbre Capital", "slug": "cumbre-capital"},
]

USERS = [
    {
        "username": "admin.plataforma",
        "email": "admin.plataforma@example.com",
        "full_name": "Administrador Plataforma",
        "is_staff": True,
        "is_superuser": True,
        "memberships": [
            {
                "organization_slug": "andes-factor",
                "role": OrganizationMembership.Role.OWNER,
                "is_default": True,
            },
            {
                "organization_slug": "boreal-finanzas",
                "role": OrganizationMembership.Role.ADMIN,
                "is_default": False,
            },
            {
                "organization_slug": "cumbre-capital",
                "role": OrganizationMembership.Role.ADMIN,
                "is_default": False,
            },
        ],
    },
    {
        "username": "analista.andes",
        "email": "analista.andes@example.com",
        "full_name": "Analista Andes",
        "is_staff": True,
        "is_superuser": False,
        "memberships": [
            {
                "organization_slug": "andes-factor",
                "role": OrganizationMembership.Role.ANALYST,
                "is_default": True,
            },
        ],
    },
    {
        "username": "operador.andes",
        "email": "operador.andes@example.com",
        "full_name": "Operador Andes",
        "is_staff": True,
        "is_superuser": False,
        "memberships": [
            {
                "organization_slug": "andes-factor",
                "role": OrganizationMembership.Role.OPERATOR,
                "is_default": True,
            },
        ],
    },
    {
        "username": "admin.boreal",
        "email": "admin.boreal@example.com",
        "full_name": "Administrador Boreal",
        "is_staff": True,
        "is_superuser": False,
        "memberships": [
            {
                "organization_slug": "boreal-finanzas",
                "role": OrganizationMembership.Role.ADMIN,
                "is_default": True,
            },
        ],
    },
    {
        "username": "analista.boreal",
        "email": "analista.boreal@example.com",
        "full_name": "Analista Boreal",
        "is_staff": True,
        "is_superuser": False,
        "memberships": [
            {
                "organization_slug": "boreal-finanzas",
                "role": OrganizationMembership.Role.ANALYST,
                "is_default": True,
            },
        ],
    },
    {
        "username": "admin.cumbre",
        "email": "admin.cumbre@example.com",
        "full_name": "Administrador Cumbre",
        "is_staff": True,
        "is_superuser": False,
        "memberships": [
            {
                "organization_slug": "cumbre-capital",
                "role": OrganizationMembership.Role.ADMIN,
                "is_default": True,
            },
        ],
    },
]


class Command(BaseCommand):
    help = "Crea organizaciones, usuarios y membresías demo para trabajar el entorno multi-tenant."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            default="Demo12345!",
            help="Contraseña que se asignará a los usuarios demo.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        password = options["password"]
        user_model = get_user_model()

        organizations_by_slug = self._create_organizations()
        users_created, users_updated = self._create_users(
            user_model=user_model,
            organizations_by_slug=organizations_by_slug,
            password=password,
        )

        self.stdout.write(self.style.SUCCESS("Datos demo generados correctamente."))
        self.stdout.write(
            f"Organizaciones activas: {Organization.objects.filter(is_active=True).count()}"
        )
        self.stdout.write(f"Usuarios creados: {users_created}")
        self.stdout.write(f"Usuarios actualizados: {users_updated}")
        self.stdout.write(
            f"Membresías activas: {OrganizationMembership.objects.active().count()}"
        )
        self.stdout.write(f"Contraseña configurada para usuarios demo: {password}")

    def _create_organizations(self):
        organizations_by_slug = {}

        for organization_data in ORGANIZATIONS:
            organization, _ = Organization.objects.update_or_create(
                slug=organization_data["slug"],
                defaults={
                    "name": organization_data["name"],
                    "is_active": True,
                },
            )
            organizations_by_slug[organization.slug] = organization

        return organizations_by_slug

    def _create_users(self, user_model, organizations_by_slug, password):
        users_created = 0
        users_updated = 0

        for user_data in USERS:
            defaults = {
                "email": user_data["email"],
                "full_name": user_data["full_name"],
                "is_staff": user_data["is_staff"],
                "is_superuser": user_data["is_superuser"],
                "is_active": True,
            }
            user, created = user_model.objects.update_or_create(
                username=user_data["username"],
                defaults=defaults,
            )
            user.set_password(password)
            user.save(update_fields=["password"])

            if created:
                users_created += 1
            else:
                users_updated += 1

            self._sync_memberships(
                user=user,
                memberships_data=user_data["memberships"],
                organizations_by_slug=organizations_by_slug,
            )

        return users_created, users_updated

    def _sync_memberships(self, user, memberships_data, organizations_by_slug):
        active_organization_ids = []

        for membership_data in memberships_data:
            organization = organizations_by_slug[membership_data["organization_slug"]]
            active_organization_ids.append(organization.id)

            OrganizationMembership.objects.update_or_create(
                user=user,
                organization=organization,
                defaults={
                    "role": membership_data["role"],
                    "is_active": True,
                    "is_default": membership_data["is_default"],
                },
            )

        (
            OrganizationMembership.objects.with_related()
            .filter(user=user)
            .exclude(organization_id__in=active_organization_ids)
            .update(is_active=False, is_default=False)
        )
