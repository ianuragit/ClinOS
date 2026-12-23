from getpass import getpass

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from clinos.models import Assignment, Facility


class Command(BaseCommand):
    help = "Create a non-admin account at the single demo facility."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("role", choices=["clinician", "reception", "auditor"])

    @transaction.atomic
    def handle(self, username, role, **options):
        if Facility.objects.count() != 1:
            raise CommandError("Requires exactly one demo facility.")
        user = User(username=username)
        password = getpass("New password: ")
        if password != getpass("Repeat password: "):
            raise CommandError("Passwords differ.")
        try:
            validate_password(password, user)
            user.set_password(password)
            user.full_clean()
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        user.save()
        Assignment.objects.create(user=user, facility=Facility.objects.get(), role=role)
