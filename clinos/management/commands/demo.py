from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from clinos.models import Assignment, Facility, Organization, Patient
from clinos.policy import audit


class Command(BaseCommand):
    help = "Initialize a new synthetic clinic and assign its first clinician."

    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, username, **options):
        user = User.objects.get(username=username, is_active=True)
        if Organization.objects.exists() or hasattr(user, "assignment"):
            raise CommandError("Demo requires an empty clinic database.")
        org = Organization.objects.create(name="Example Health")
        facility = Facility.objects.create(name="Willow Clinic", organization=org)
        Assignment.objects.create(user=user, facility=facility, role="clinician")
        for name, birth in [
            ("Mira Example", "1991-05-16"),
            ("Sam Sample", "1980-11-21"),
            ("Alex Demo", "2001-03-07"),
        ]:
            patient = Patient.objects.create(
                author=user, facility=facility, name=name, birth_date=birth
            )
            audit(user, "demo.patient.create", patient.pk)
