import datetime
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase
from django.utils import timezone
from fhir.resources.capabilitystatement import CapabilityStatement
from fhir.resources.encounter import Encounter as EncounterResource
from fhir.resources.patient import Patient as PatientResource

from .forms import Registration
from .models import Assignment, Audit, Encounter, Facility, Organization, Patient


def assign(name, facility, role="clinician", password=None):
    user = User.objects.create_user(name, password=password)
    Assignment.objects.create(user=user, facility=facility, role=role)
    return user


def clinic(name="Test"):
    return Facility.objects.create(
        name="Clinic", organization=Organization.objects.create(name=name)
    )


class Records(TestCase):
    def setUp(self):
        self.site = clinic()
        self.user = assign("staff", self.site)
        self.client.force_login(self.user)
        self.data = {"name": "Ali Example", "birth_date": "2002-04-02"}
        self.client.post("/patients/new/", self.data)
        self.patient = Patient.objects.get()
        self.path = f"/patients/{self.patient.pk}/"
        self.new = self.path + "encounters/new/"
        self.entry = {
            "submission": self.client.get(self.new)
            .context["form"]
            .initial["submission"],
            "reason": "Follow-up",
            "confirm": self.patient.mrn,
        }

    def test_walk_in_retry(self):
        for _ in range(2):
            self.assertRedirects(self.client.post(self.new, self.entry), self.path)
        changed = {**self.entry, "reason": "Different reason"}
        self.assertContains(self.client.post(self.new, changed), "already submitted")
        self.assertEqual(Encounter.objects.get().reason, self.entry["reason"])
        self.assertEqual(Audit.objects.filter(action="encounter.create").count(), 1)
        fresh = self.client.get(self.new).context["form"].initial["submission"]
        self.assertRedirects(
            self.client.post(self.new, {**changed, "submission": fresh}), self.path
        )
        self.assertEqual(Encounter.objects.count(), 2)

    def test_walk_in_form_scope(self):
        other = Patient.objects.create(
            author=self.user, facility=self.site, name="Other", birth_date="1990-01-01"
        )
        self.assertContains(
            self.client.post(
                f"/patients/{other.pk}/encounters/new/",
                {**self.entry, "confirm": other.mrn},
            ),
            "Reopen",
        )
        self.client.force_login(assign("colleague", self.site))
        self.assertContains(self.client.post(self.new, self.entry), "Reopen")
        self.assertFalse(Encounter.objects.exists())

    def test_birth_date(self):
        self.assertFalse(
            Registration(
                {
                    **self.data,
                    "birth_date": timezone.localdate() + datetime.timedelta(days=1),
                }
            ).is_valid()
        )

    def test_identity(self):
        self.assertContains(
            self.client.post("/patients/new/", self.data), "Possible duplicate"
        )
        self.assertContains(
            self.client.post(self.new, {**self.entry, "confirm": "WRONG"}),
            "does not match",
        )
        self.assertFalse(Encounter.objects.exists())
        self.assertEqual(Patient.objects.count(), 1)

    def test_transaction(self):
        with (
            patch("clinos.records.audit", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            self.client.post("/patients/new/", {**self.data, "name": "Demo"})
        self.assertEqual(Patient.objects.count(), 1)

    def test_reads(self):
        self.assertRedirects(self.client.post(self.new, self.entry), self.path)
        visit = Encounter.objects.get()
        self.assertEqual(visit.author, self.user)
        for obj in [self.patient, visit]:
            kind = type(obj).__name__
            response = self.client.get(f"/api/v1/{kind.lower()}s/{obj.pk}/")
            self.assertEqual(response.json()["id"], str(obj.pk))
            self.assertIn("no-store", response["Cache-Control"])
            resource = self.client.get(f"/fhir/r4/{kind}/{obj.pk}")
            self.assertEqual(resource["Content-Type"], "application/fhir+json")
            if obj == visit:
                encounter = EncounterResource.parse_raw(resource.content).dict()
                self.assertEqual(encounter["id"], str(obj.pk))
                self.assertEqual(
                    encounter["subject"]["reference"], f"Patient/{self.patient.pk}"
                )
                self.assertEqual(encounter["reasonCode"][0]["text"], "Follow-up")
            else:
                patient = PatientResource.parse_raw(resource.content).dict()
                self.assertEqual(patient["id"], str(obj.pk))
                self.assertEqual(patient["name"][0]["text"], self.patient.name)
        capabilities = CapabilityStatement.parse_raw(
            self.client.get("/fhir/r4/metadata").content
        )
        self.assertEqual(capabilities.fhirVersion, "4.0.1")
        self.assertTrue(
            {
                "login",
                "patient.create",
                "encounter.create",
                "fhir.Encounter.read",
                "api.Patient.read",
            }
            <= set(Audit.objects.values_list("action", flat=True))
        )

    def test_boundaries(self):
        self.client.post(self.new, self.entry)
        visit = Encounter.objects.get()
        for site in [
            clinic("Other"),
            Facility.objects.create(name="Branch", organization=self.site.organization),
        ]:
            self.client.force_login(assign(str(site.pk), site))
            self.assertNotContains(
                self.client.post("/", {"q": self.patient.mrn}), self.patient.name
            )
            for path in [
                self.path,
                self.new,
                f"/api/v1/patients/{self.patient.pk}/",
                f"/fhir/r4/Patient/{self.patient.pk}",
                f"/fhir/r4/Encounter/{visit.pk}",
                f"/api/v1/encounters/{visit.pk}/",
            ]:
                self.assertEqual(self.client.get(path).status_code, 404)
            self.assertEqual(self.client.post(self.new, self.entry).status_code, 404)
        self.assertEqual(Encounter.objects.count(), 1)

    def test_roles(self):
        self.client.post(self.new, self.entry)
        self.client.logout()
        api = f"/api/v1/patients/{self.patient.pk}/"
        self.assertEqual(self.client.get(api).status_code, 401)
        self.assertEqual(self.client.get(self.path).status_code, 302)
        self.client.force_login(assign("front", self.site, "reception"))
        self.assertNotContains(self.client.get(self.path), "Follow-up")
        self.assertEqual(self.client.post(self.new, self.entry).status_code, 403)
        self.assertEqual(self.client.get(api).status_code, 403)
        self.client.force_login(assign("review", self.site, "auditor"))
        self.assertContains(self.client.get("/"), "patient.create")
        self.assertNotContains(self.client.get("/"), self.patient.name)
        self.assertEqual(self.client.get(self.path).status_code, 403)
        self.client.force_login(User.objects.create_superuser("root"))
        self.assertEqual(self.client.get(self.path).status_code, 403)
        self.assertTrue(Audit.objects.filter(action="denied.profile").exists())

    def test_csrf_and_lockout(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(self.new, self.entry).status_code, 403)
        self.client.logout()
        for _ in range(5):
            response = self.client.post(
                "/login/", {"username": "staff", "password": "incorrect"}
            )
        self.assertEqual(response.status_code, 429)


class Demo(TestCase):
    def test_seed(self):
        User.objects.create_user("first")
        call_command("demo", "first")
        self.assertEqual(Patient.objects.count(), 3)
        with self.assertRaises(CommandError):
            call_command("demo", "first")

    def test_provisioning(self):
        clinic()
        with (
            patch("clinos.management.commands.addstaff.getpass", return_value="short"),
            self.assertRaises(CommandError),
        ):
            call_command("addstaff", "review", "auditor")
        with patch(
            "clinos.management.commands.addstaff.getpass",
            return_value="fictional strong sample 654",
        ):
            call_command("addstaff", "review", "auditor")
        reviewer = User.objects.get(username="review")
        self.assertFalse(reviewer.is_superuser)
        self.assertEqual(reviewer.assignment.role, "auditor")
