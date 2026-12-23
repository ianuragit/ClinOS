from unittest.mock import patch

from django.test import Client
from fhir.resources.observation import Observation as FHIRObservation

from .models import (
    Allergy,
    Audit,
    Correction,
    Diagnosis,
    Encounter,
    Medication,
    Note,
    Observation,
    Patient,
    Prescription,
)
from .test_care import ClinicCase

RX = {
    "name": "Example product",
    "strength": "Demo strength",
    "dose": "Demo amount",
    "route": "Demo route",
    "frequency": "Demo frequency",
    "duration": "Demo duration",
    "quantity": "Demo quantity",
    "instructions": "Synthetic only",
}
ALLERGY = {
    "name": "Demo allergen",
    "reaction": "Test reaction",
    "severity": "unknown",
    "verification": "reported",
}
MED = {"name": "Sample product", "instructions": "As reported", "source": "patient"}
DX = {"name": "Sample diagnosis", "verification": "confirmed"}
SOAP = {
    "subjective": "Report",
    "objective": "Exam",
    "assessment": "Review",
    "plan": "Follow-up",
}


class History(ClinicCase):
    def setUp(self):
        super().setUp()
        self.visit = Encounter.objects.create(
            patient=self.patient, reason="Example", author=self.staff
        )
        self.url = f"/encounters/{self.visit.pk}/"

    def submit(self, path, **values):
        self.visit.refresh_from_db()
        self.patient.refresh_from_db()
        return self.client.post(
            self.url + path + "/",
            {
                **self.confirm,
                "revision": self.visit.revision,
                "history_revision": self.patient.history_revision,
                **values,
            },
        )

    def test_history_and_resolution(self):
        for key, model, data in [
            ("diagnosis", Diagnosis, DX),
            ("allergy", Allergy, ALLERGY),
            ("medication", Medication, MED),
        ]:
            self.assertEqual(self.submit(f"history/{key}", **data).status_code, 302)
            item = model._default_manager.get()
            self.assertEqual(item.author, self.staff)
            self.assertContains(
                self.client.get(f"/patients/{self.patient.pk}/"), item.name
            )
            path = f"history/{key}/{item.pk}/end"
            self.assertTrue(self.submit(path).context["form"].errors)
            self.assertEqual(self.submit(path, reason="Review").status_code, 302)
            self.assertEqual(self.submit(path, reason="Retry").status_code, 409)
            item.refresh_from_db()
            self.assertEqual(item.end_reason, "Review")
            self.assertEqual(item.ended_by, self.staff)
        self.assertTrue(Medication.objects.get().stopped)
        self.assertTrue(Audit.objects.filter(action="allergy.end").exists())

    def test_validation(self):
        for kind, data in [
            ("diagnosis", dict(DX, code="test")),
            ("diagnosis", dict(DX, onset="1900-01-01")),
            ("medication", dict(MED, started="2021-01-01", stopped="2020-01-01")),
            ("allergy", dict(ALLERGY, confirm="wrong")),
            ("prescription", dict(RX, dose="")),
        ]:
            self.assertTrue(
                self.submit(f"history/{kind}", **data).context["form"].errors
            )
        self.patient.refresh_from_db()
        self.assertEqual(self.patient.history_revision, 0)
        self.submit("history/medication", **MED, stopped="2020-01-01")
        self.assertTrue(Medication.objects.get().ended)

    def test_prescription_review(self):
        self.submit("history/prescription", **RX)
        rx = Prescription.objects.get()
        path = f"history/prescription/{rx.pk}"
        self.submit("draft", body="Reviewed")
        self.submit("sign")
        self.assertEqual(self.submit("complete").status_code, 409)
        self.client.force_login(self.peer)
        self.assertEqual(self.submit(path + "/sign", reviewed=True).status_code, 403)
        self.client.force_login(self.staff)
        self.assertTrue(self.submit(path + "/sign").context["form"].errors)
        other = Encounter.objects.create(
            patient=self.patient, reason="Another visit", author=self.peer
        )
        self.client.post(
            f"/encounters/{other.pk}/history/allergy/",
            {**self.confirm, **ALLERGY, "revision": 0, "history_revision": 1},
        )
        self.assertEqual(
            self.submit(path + "/sign", reviewed=True, history_revision=1).status_code,
            409,
        )
        self.assertContains(
            self.client.get(self.url + path + "/sign/"), "Demo allergen"
        )
        self.assertEqual(
            self.submit(path + "/sign", reviewed=True, dose="Tampered").status_code, 302
        )
        self.assertEqual(self.submit(path + "/sign", reviewed=True).status_code, 409)
        self.assertEqual(self.submit("complete").status_code, 302)
        self.assertEqual(self.submit("history/diagnosis", **DX).status_code, 409)
        self.assertEqual(
            self.submit(path + "/end", reason="Cancelled").status_code, 302
        )
        rx.refresh_from_db()
        self.assertEqual(rx.signed_by, self.staff)
        self.assertTrue(rx.ended)
        self.assertEqual(rx.dose, RX["dose"])
        self.assertEqual(rx.reviewed_revision, 2)
        self.assertFalse(Medication.objects.exists())

    def test_soap(self):
        self.assertTrue(
            self.submit("soap", **dict(SOAP, plan="")).context["form"].errors
        )
        self.assertEqual(self.submit("soap", **SOAP).status_code, 302)
        self.assertTrue(self.submit("draft", body="Replace").context["form"].errors)
        self.submit("sign", plan="Tampered")
        self.submit("complete")
        self.assertEqual(
            self.submit(
                "amend", **dict(SOAP, plan="Change"), rationale="Review"
            ).status_code,
            302,
        )
        self.assertEqual(Note.objects.get(version=2).soap, SOAP)
        self.assertEqual(Note.objects.get(version=3).soap["plan"], "Change")
        self.assertContains(self.client.get(self.url), "SOAP note")

    def test_correction_and_withdrawal(self):
        self.submit("vitals", systolic=125, diastolic=75)
        original = Observation.objects.get()
        self.submit("draft", body="Done")
        self.submit("sign")
        self.submit("complete")
        path = f"observations/{original.pk}/replace"
        self.assertTrue(
            self.submit(path, reason="Error", systolic=130).context["form"].errors
        )
        self.assertEqual(
            self.submit(path, reason="Error", systolic=130, diastolic=85).status_code,
            302,
        )
        self.assertEqual(
            self.submit(path, reason="Retry", systolic=130, diastolic=85).status_code,
            409,
        )
        correction = Correction.objects.get()
        replacement = correction.replacement
        assert replacement
        self.assertEqual(replacement.original_time, original.created)
        self.assertEqual(correction.original.value, 125)
        self.assertEqual(correction.author, self.staff)
        for row, status in [(original, "entered-in-error"), (replacement, "corrected")]:
            response = self.client.get(f"/fhir/r4/Observation/{row.pk}")
            FHIRObservation.parse_raw(response.content)
            wire = response.json()
            self.assertEqual(wire["status"], status)
            api = self.client.get(f"/api/v1/observations/{row.pk}/").json()
            self.assertEqual(api["status"], status)
            if row == original:
                self.assertNotIn("component", wire)
                self.assertNotIn("value", api)
                self.assertEqual(api["replacement_id"], str(replacement.pk))
            else:
                self.assertEqual(wire["component"][0]["valueQuantity"]["value"], 130)
        self.assertEqual(
            self.submit(
                f"observations/{replacement.pk}/withdraw", reason="Invalid"
            ).status_code,
            302,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/encounters/{self.visit.pk}/").json()[
                "observation_ids"
            ],
            [],
        )
        self.assertEqual(Correction.objects.count(), 2)

    def test_scope(self):
        self.submit("history/allergy", **ALLERGY)
        self.submit("vitals", pulse=62)
        obs = Observation.objects.get()
        other = Patient.objects.create(
            author=self.staff, facility=self.site, name="Test", birth_date="2000-01-01"
        )
        visit = Encounter.objects.create(
            author=self.staff, patient=other, reason="Other"
        )
        for path in [
            f"history/allergy/{Allergy.objects.get().pk}/end",
            f"observations/{obs.pk}/withdraw",
        ]:
            self.assertEqual(
                self.client.get(f"/encounters/{visit.pk}/{path}/").status_code, 404
            )
        for user, status in [(self.desk, 403), (self.outside, 404)]:
            self.client.force_login(user)
            self.assertEqual(
                self.submit("history/prescription", **RX).status_code, status
            )
            self.assertEqual(
                self.submit(
                    f"observations/{obs.pk}/withdraw", reason="Error"
                ).status_code,
                status,
            )
            self.assertNotContains(
                self.client.get(f"/patients/{self.patient.pk}/"),
                "Demo allergen",
                status_code=200 if user == self.desk else 404,
            )
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(
            client.post(self.url + "history/allergy/", ALLERGY).status_code, 403
        )

    def test_rollback(self):
        with (
            patch("clinos.history.audit", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            self.submit("history/allergy", **ALLERGY)
        self.assertFalse(Allergy.objects.exists())
        self.assertEqual(Patient.objects.get().history_revision, 0)
        self.assertEqual(Encounter.objects.get().revision, 0)
