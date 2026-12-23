from base64 import b64decode
from datetime import timedelta
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from .exchange import ADAPTERS
from .models import (
    Allergy,
    Audit,
    Diagnosis,
    Document,
    Encounter,
    Medication,
    Note,
    Observation,
    Prescription,
    Report,
    Request,
)
from .test_care import ClinicCase
from .test_history import ALLERGY, DX, MED, RX


class Coordination(ClinicCase):
    def setUp(self):
        super().setUp()
        self.visit = Encounter.objects.create(
            author=self.staff, patient=self.patient, reason="Review"
        )
        self.url = f"/encounters/{self.visit.pk}/"
        self.order = {
            "title": "Example service",
            "priority": "urgent",
            "indication": "Review findings",
            "owner": self.peer.pk,
            "due": timezone.localdate(),
        }
        self.report = {
            "source": "Fictional service",
            "flag": "critical",
            "findings": "Synthetic finding",
            "status": "final",
        }
        self.doc = {
            "source": "Example clinic",
            "category": "letter",
            "date": timezone.localdate(),
            "title": "Test letter",
        }

    def post(self, action, target=None, **data):
        self.visit.refresh_from_db()
        suffix = f"{target.pk}/" if target else ""
        return self.client.post(
            f"{self.url}work/{action}/{suffix}",
            {**self.confirm, "revision": self.visit.revision, **data},
        )

    def read(self, kind, row):
        response = self.client.get(f"/fhir/r4/{kind}/{row.pk}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/fhir+json")
        data = response.json()
        ADAPTERS[kind][1].parse_raw(response.content)
        self.assertEqual(data["resourceType"], kind)
        key = {"Task": "for", "AllergyIntolerance": "patient"}.get(kind, "subject")
        self.assertEqual(data[key]["reference"], f"Patient/{self.patient.pk}")
        return data

    def test_result_lifecycle(self):
        self.assertEqual(self.post("lab", **self.order).status_code, 302)
        order = Request.objects.get()
        self.assertEqual(self.read("ServiceRequest", order)["status"], "active")
        self.assertEqual(self.post("finish", order, outcome="Bypass").status_code, 409)
        self.post("result", order, **dict(self.report, status="preliminary"))
        preliminary = Report.objects.get()
        self.assertEqual(self.post("cancel", order, outcome="Cancel").status_code, 409)
        self.assertEqual(self.post("result", order, **self.report).status_code, 302)
        report = Report.objects.get(version=2)
        self.assertEqual(
            self.post("ack", preliminary, verified=True, review="Late").status_code, 409
        )
        self.assertEqual(
            self.read("DiagnosticReport", report)["basedOn"][0]["reference"],
            f"ServiceRequest/{order.pk}",
        )
        self.assertContains(self.client.get("/worklist/"), "Critical")
        self.assertTrue(
            self.post("ack", report, review="Missing checkbox").context["form"].errors
        )
        self.client.force_login(self.peer)
        self.assertEqual(
            self.post(
                "ack", report, verified=True, review="Review completed"
            ).status_code,
            302,
        )
        self.assertEqual(
            self.post("ack", report, verified=True, review="Replay").status_code, 409
        )
        self.assertNotContains(self.client.get("/worklist/"), "Critical")
        self.assertTrue(
            self.post("result", order, **self.report).context["form"].errors
        )
        corrected = dict(self.report, status="corrected", findings="Revised result")
        self.assertTrue(self.post("result", order, **corrected).context["form"].errors)
        self.assertEqual(
            self.post("result", order, **corrected, reason="Transcription").status_code,
            302,
        )
        report.refresh_from_db()
        self.assertEqual(report.reviewer, self.peer)
        self.assertTrue(report.superseded)
        self.assertContains(self.client.get("/worklist/"), "Critical")
        self.assertEqual(
            self.client.get(f"/fhir/r4/DiagnosticReport/{report.pk}").status_code, 404
        )
        self.assertEqual(
            self.read("DiagnosticReport", Report.objects.get(version=3))["status"],
            "corrected",
        )
        summary = self.client.get(self.url + "summary/")
        self.assertContains(summary, "Revised result")
        self.assertNotContains(summary, "Synthetic finding")
        self.assertTrue(
            Audit.objects.filter(action="coordination.ack", target=report.pk).exists()
        )

    def test_orders_and_followups(self):
        for bad in [
            {"owner": self.outside.pk},
            {"owner": self.desk.pk},
            {"confirm": "wrong"},
            {"due": timezone.localdate() - timedelta(days=1)},
        ]:
            self.assertTrue(
                self.post("lab", **{**self.order, **bad}).context["form"].errors
            )
        self.assertTrue(self.post("referral", **self.order).context["form"].errors)
        self.assertFalse(Request.objects.exists())
        for kind in ["imaging", "referral", "followup"]:
            self.assertEqual(
                self.post(
                    kind, **self.order, destination="Example specialist"
                ).status_code,
                302,
            )
            item = Request.objects.get(kind=kind)
            self.assertEqual(item.author, self.staff)
            if kind == "imaging":
                self.assertEqual(
                    self.post("cancel", item, outcome="Duplicate").status_code, 302
                )
                self.assertEqual(
                    self.post("result", item, **self.report).status_code, 409
                )
                self.assertEqual(self.read("ServiceRequest", item)["status"], "revoked")
            else:
                self.assertEqual(
                    self.post("result", item, **self.report).status_code, 409
                )
                self.assertEqual(
                    self.post("finish", item, outcome="Completed").status_code, 302
                )
                self.assertEqual(
                    self.post("cancel", item, outcome="Late").status_code, 409
                )
                self.assertEqual(
                    self.read("Task" if kind == "followup" else "ServiceRequest", item)[
                        "status"
                    ],
                    "completed",
                )
        self.assertEqual(
            self.client.get(f"/fhir/r4/ServiceRequest/{item.pk}").status_code, 404
        )

    def test_after_completion(self):
        self.post("imaging", **self.order)
        item = Request.objects.get()
        self.visit.completed = timezone.now()
        self.visit.save(update_fields=["completed"])
        self.assertEqual(self.post("lab", **self.order).status_code, 409)
        self.assertEqual(self.post("result", item, **self.report).status_code, 302)
        self.assertEqual(self.post("followup", **self.order).status_code, 302)
        self.assertEqual(
            self.post("document", **self.doc, body="Later report").status_code, 302
        )

    def test_documents(self):
        self.assertEqual(
            self.post(
                "document",
                **self.doc,
                upload=SimpleUploadedFile("huge.txt", b"x" * 260000),
            ).status_code,
            413,
        )
        response = self.client.get(self.url + "work/document/")
        self.assertFalse(response.context["form"].is_bound)
        self.assertContains(response, 'name="revision" value="0"')
        for name, body in [
            ("bad.exe", b"data"),
            ("large.txt", b"x" * 50001),
            ("bad.txt", b"\xff"),
            ("test.txt", b"abc\x00"),
        ]:
            self.assertTrue(
                self.post("document", **self.doc, upload=SimpleUploadedFile(name, body))
                .context["form"]
                .errors
            )
        content = b"<script>example</script>"
        self.assertEqual(
            self.post(
                "document",
                **self.doc,
                upload=SimpleUploadedFile("example.txt", content),
            ).status_code,
            302,
        )
        doc = Document.objects.get()
        self.assertTrue(doc.imported)
        self.assertContains(self.client.get(self.url), "&lt;script&gt;example")
        url = f"/documents/{doc.pk}/download/"
        download = self.client.get(url)
        self.assertEqual(download.content, content)
        self.assertIn("attachment", download["Content-Disposition"])
        self.assertIn("no-store", download["Cache-Control"])
        self.assertEqual(
            b64decode(
                self.read("DocumentReference", doc)["content"][0]["attachment"]["data"]
            ),
            content,
        )
        self.assertEqual(
            self.post("withdraw", doc, outcome="Wrong document").status_code, 302
        )
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(
            self.client.get(f"/fhir/r4/DocumentReference/{doc.pk}").status_code, 404
        )
        self.assertNotContains(self.client.get(self.url + "summary/"), doc.title)

    def test_history_r4(self):
        for model, data, kind in [
            (Diagnosis, DX, "Condition"),
            (Allergy, ALLERGY, "AllergyIntolerance"),
            (Medication, MED, "MedicationStatement"),
        ]:
            item = model._default_manager.create(
                encounter=self.visit, author=self.staff, **data
            )
            self.read(kind, item)
        rx = Prescription.objects.create(encounter=self.visit, author=self.staff, **RX)
        self.assertEqual(
            self.client.get(f"/fhir/r4/MedicationRequest/{rx.pk}").status_code, 404
        )
        rx.signed = timezone.now()
        rx.signed_by = self.staff
        rx.save()
        self.assertEqual(self.read("MedicationRequest", rx)["status"], "active")
        capabilities = self.client.get("/fhir/r4/metadata").json()
        self.assertTrue(
            set(ADAPTERS)
            <= {item["type"] for item in capabilities["rest"][0]["resource"]}
        )

    def test_protection(self):
        self.post("document", **self.doc, body="Protected text")
        self.post("lab", **self.order)
        order = Request.objects.get()
        doc = Document.objects.get()
        other = Encounter.objects.create(
            patient=self.patient, author=self.staff, reason="Other"
        )
        self.assertEqual(
            self.client.get(
                f"/encounters/{other.pk}/work/result/{order.pk}/"
            ).status_code,
            404,
        )
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(
            client.post(self.url + "work/lab/", self.order).status_code, 403
        )
        for user, status in [(self.desk, 403), (self.outside, 404)]:
            self.client.force_login(user)
            for url in [
                self.url + "summary/",
                f"/documents/{doc.pk}/download/",
                f"/fhir/r4/DocumentReference/{doc.pk}",
                f"/fhir/r4/ServiceRequest/{order.pk}",
            ]:
                self.assertEqual(self.client.get(url).status_code, status)
            self.assertEqual(
                self.post("result", order, **self.report).status_code, status
            )
        self.assertNotContains(self.client.get("/worklist/"), order.title)
        self.assertFalse(Report.objects.exists())

    def test_summary_excludes_drafts_and_withdrawn_values(self):
        Note.objects.create(
            encounter=self.visit,
            author=self.staff,
            body="Draft note",
            version=1,
            state="draft",
        )
        obs = Observation.objects.create(
            encounter=self.visit, author=self.staff, kind="pulse", value=71
        )
        self.client.post(
            f"{self.url}observations/{obs.pk}/withdraw/",
            {**self.confirm, "revision": 0, "reason": "Error"},
        )
        response = self.client.get(self.url + "summary/")
        self.assertNotContains(response, "Draft note")
        self.assertNotContains(response, "71 beats/min")
        self.assertContains(response, "No signed note")
        self.assertTrue(Audit.objects.filter(action="summary.read").exists())

    def test_rollback_and_replay(self):
        with (
            patch("clinos.coordination.audit", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            self.post("lab", **self.order)
        self.assertFalse(Request.objects.exists())
        self.post("lab", **self.order)
        self.assertEqual(self.post("lab", revision=0, **self.order).status_code, 409)
        self.assertEqual(Request.objects.count(), 1)
