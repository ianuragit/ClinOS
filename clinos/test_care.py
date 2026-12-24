import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.db import connections
from django.test import Client, TestCase, TransactionTestCase, skipUnlessDBFeature
from django.utils import timezone
from fhir.resources.encounter import Encounter as R4Encounter
from fhir.resources.observation import Observation as R4Observation

from .models import Appointment, Audit, Encounter, Note, Observation, Patient
from .tests import assign, clinic


class ClinicCase(TestCase):
    def setUp(self):
        self.site = clinic()
        self.staff = assign("clinician", self.site)
        self.desk = assign("reception", self.site, "reception")
        self.peer = assign("colleague", self.site)
        self.outside = assign("outsider", clinic("Other"))
        self.client.force_login(self.staff)
        self.patient = Patient.objects.create(
            facility=self.site,
            name="Example Person",
            birth_date="1994-02-02",
            author=self.staff,
        )
        self.confirm = {"confirm": self.patient.mrn}


class Schedule(ClinicCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.desk)
        self.url = f"/patients/{self.patient.pk}/book/"
        self.slot = (timezone.localdate() + dt.timedelta(days=2)).isoformat() + "T10:30"
        self.booking = {**self.confirm, "clinician": self.staff.pk, "starts": self.slot}

    def test_slot_constraints(self):
        self.assertEqual(self.client.post(self.url, self.booking).status_code, 302)
        item = Appointment.objects.get()
        self.assertEqual(item.author, self.desk)
        self.assertContains(
            self.client.post(self.url, {**self.booking, "clinician": self.peer.pk}),
            "already booked",
        )
        other = Patient.objects.create(
            facility=self.site,
            name="Example Two",
            birth_date="2000-01-01",
            author=self.staff,
        )
        self.assertContains(
            self.client.post(
                f"/patients/{other.pk}/book/", {**self.booking, "confirm": other.mrn}
            ),
            "already booked",
        )
        self.assertContains(
            self.client.get("/schedule/", {"date": self.slot[:10]}), self.patient.name
        )
        self.assertEqual(
            self.client.post(
                f"/appointments/{item.pk}/check-in/", self.confirm
            ).status_code,
            409,
        )
        cancel = f"/appointments/{item.pk}/cancel/"
        self.assertEqual(self.client.post(cancel, self.confirm).status_code, 302)
        self.assertEqual(self.client.post(cancel, self.confirm).status_code, 409)
        self.assertEqual(self.client.post(self.url, self.booking).status_code, 302)
        self.assertEqual(Appointment.objects.count(), 2)

    def test_invalid_booking(self):
        for bad in [
            {"clinician": self.outside.pk},
            {"clinician": self.desk.pk},
            {"starts": "2000-01-01T10:30"},
            {"starts": self.slot[:-2] + "17"},
            {"confirm": "wrong"},
        ]:
            response = self.client.post(self.url, {**self.booking, **bad})
            self.assertTrue(response.context["form"].errors)
        with timezone.override("America/New_York"):
            for date in ["2035-03-11T02:30", "2035-11-04T01:30"]:
                response = self.client.post(self.url, {**self.booking, "starts": date})
                self.assertTrue(response.context["form"].errors)
        self.assertFalse(Appointment.objects.exists())

    def test_queue_and_completion(self):
        item = Appointment.objects.create(
            patient=self.patient,
            clinician=self.staff,
            starts=timezone.now(),
            author=self.desk,
        )
        path = f"/appointments/{item.pk}/"
        visit_data = {**self.confirm, "reason": "Synthetic visit"}
        self.assertContains(
            self.client.post(path + "check-in/", {"confirm": "wrong"}), "does not match"
        )
        self.assertEqual(
            self.client.post(path + "check-in/", self.confirm).status_code, 302
        )
        self.assertEqual(
            self.client.post(path + "check-in/", self.confirm).status_code, 409
        )
        self.assertEqual(self.client.post(path + "start/", visit_data).status_code, 403)
        self.client.force_login(self.outside)
        self.assertNotContains(self.client.get("/schedule/"), self.patient.name)
        self.assertEqual(
            self.client.post(path + "cancel/", self.confirm).status_code, 404
        )
        self.client.force_login(self.peer)
        self.assertEqual(self.client.post(path + "start/", visit_data).status_code, 403)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(path + "start/", visit_data).status_code, 302)
        self.assertEqual(self.client.post(path + "start/", visit_data).status_code, 409)
        self.assertEqual(
            self.client.post(path + "cancel/", self.confirm).status_code, 409
        )
        visit = Encounter.objects.get()
        self.assertEqual(visit.patient, self.patient)
        self.assertEqual(visit.appointment, item)
        for revision, action in enumerate(["draft", "sign", "complete"]):
            result = self.client.post(
                f"/encounters/{visit.pk}/{action}/",
                {**self.confirm, "body": "Synthetic note", "revision": revision},
            )
            self.assertEqual(result.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.state, "completed")
        self.assertEqual(item.checked_by, self.desk)
        self.assertTrue(item.checked_in)
        self.assertTrue(
            Audit.objects.filter(action="appointment.complete", target=item.pk).exists()
        )


class Chart(ClinicCase):
    def setUp(self):
        super().setUp()
        self.visit = Encounter.objects.create(
            patient=self.patient, reason="Consultation", author=self.staff
        )
        self.url = f"/encounters/{self.visit.pk}/"

    def send(self, action, revision, **values):
        return self.client.post(
            self.url + action + "/", {**self.confirm, "revision": revision, **values}
        )

    def test_note_lifecycle(self):
        self.assertEqual(self.send("complete", 0).status_code, 409)
        self.assertEqual(self.send("draft", 0, body="First").status_code, 302)
        self.assertEqual(self.send("draft", 0, body="Stale").status_code, 409)
        self.assertEqual(self.send("complete", 1).status_code, 409)
        self.assertEqual(self.send("draft", 1, body="Second").status_code, 302)
        self.client.force_login(self.peer)
        self.assertEqual(self.send("sign", 2).status_code, 403)
        self.client.force_login(self.staff)
        self.assertEqual(self.send("sign", 2, body="Substitution").status_code, 302)
        self.assertEqual(self.send("draft", 3, body="Overwrite").status_code, 409)
        self.assertEqual(self.send("complete", 3).status_code, 302)
        self.assertEqual(self.send("complete", 4).status_code, 409)
        self.assertEqual(self.send("vitals", 4, pulse=50).status_code, 409)
        self.assertContains(self.send("amend", 4, body="Corrected"), "required")
        self.client.force_login(self.peer)
        self.assertEqual(
            self.send(
                "amend", 4, body="Corrected", rationale="Clarification"
            ).status_code,
            302,
        )
        self.assertEqual(
            self.send("amend", 4, body="Late", rationale="Retry").status_code, 409
        )
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.completed_by, self.staff)
        self.assertEqual(self.visit.revision, 5)
        self.assertEqual(
            list(Note.objects.values_list("body", "state")),
            [
                ("Corrected", "amended"),
                ("Second", "signed"),
                ("Second", "draft"),
                ("First", "draft"),
            ],
        )
        self.assertEqual(Note.objects.get(version=4).author, self.peer)
        self.assertContains(self.client.get(self.url), "Clarification")
        result = R4Encounter.parse_raw(
            self.client.get(f"/fhir/r4/Encounter/{self.visit.pk}").content
        ).dict()
        self.assertEqual(result["status"], "finished")
        self.assertIn("end", result["period"])
        self.assertTrue(
            Audit.objects.filter(action="note.amend", actor=self.peer).exists()
        )

    def test_measurement_errors(self):
        for bad in [
            {},
            {"weight": "0"},
            {"systolic": "123"},
            {"diastolic": "70"},
            {"systolic": 80, "diastolic": 90},
            {"saturation": 101},
            {"pulse": "7.5"},
            {"temperature": "NaN"},
            {"respirations": -1},
            {"height": 301},
            {"pulse": 60, "confirm": "wrong"},
        ]:
            assert isinstance(bad, dict)
            with self.subTest(bad=bad):
                self.assertTrue(self.send("vitals", 0, **bad).context["form"].errors)
        self.assertFalse(Observation.objects.exists())

    def test_vitals_r4(self):
        self.assertEqual(
            self.send(
                "vitals",
                0,
                pulse=70,
                saturation=99,
                respirations=18,
                systolic=120,
                diastolic=80,
                height="165.5",
                weight="55.125",
                temperature="37.2",
                context="Seated",
            ).status_code,
            302,
        )
        self.assertEqual(self.send("vitals", 0, pulse=70).status_code, 409)
        self.assertEqual(Observation.objects.count(), 7)
        self.assertEqual(Audit.objects.filter(action="observation.create").count(), 7)
        self.assertContains(self.client.get(self.url), "120/80 mmHg")
        self.assertContains(self.client.get("/fhir/r4/metadata"), "Observation")
        api = self.client.get(f"/api/v1/encounters/{self.visit.pk}/").json()
        self.assertEqual(len(api["observation_ids"]), 7)
        codes = {}
        for obs in Observation.objects.all():
            response = self.client.get(f"/fhir/r4/Observation/{obs.pk}")
            self.assertEqual(response["Content-Type"], "application/fhir+json")
            R4Observation.parse_raw(response.content)
            data = response.json()
            self.assertEqual(
                data["encounter"]["reference"], f"Encounter/{self.visit.pk}"
            )
            self.assertEqual(data["subject"]["reference"], f"Patient/{self.patient.pk}")
            self.assertEqual(data["status"], "final")
            self.assertEqual(data["note"][0]["text"], "Seated")
            self.assertEqual(data["performer"][0]["display"], "clinician")
            code = data["code"]["coding"][0]["code"]
            local = self.client.get(f"/api/v1/observations/{obs.pk}/").json()
            if obs.kind == "pressure":
                self.assertEqual(code, "85354-9")
                self.assertNotIn("valueQuantity", data)
                self.assertEqual(
                    [
                        (
                            c["code"]["coding"][0]["code"],
                            c["valueQuantity"]["value"],
                            c["valueQuantity"]["code"],
                        )
                        for c in data["component"]
                    ],
                    [("8480-6", 120, "mm[Hg]"), ("8462-4", 80, "mm[Hg]")],
                )
                self.assertEqual(local["diastolic"], 80)
            else:
                codes[code] = (
                    data["valueQuantity"]["value"],
                    data["valueQuantity"]["code"],
                )
                self.assertEqual(local["unit"], codes[code][1])
        self.assertEqual(
            codes,
            {
                "8867-4": (70, "/min"),
                "9279-1": (18, "/min"),
                "2708-6": (99, "%"),
                "8310-5": (37.2, "Cel"),
                "8302-2": (165.5, "cm"),
                "29463-7": (55.125, "kg"),
            },
        )

    def test_protection(self):
        self.send("vitals", 0, pulse=77)
        obs = Observation.objects.get()
        for user, status in [
            (self.outside, 404),
            (self.desk, 403),
            (assign("auditor", self.site, "auditor"), 403),
        ]:
            self.client.force_login(user)
            for path in [
                self.url,
                f"/fhir/r4/Observation/{obs.pk}",
                f"/api/v1/observations/{obs.pk}/",
            ]:
                self.assertEqual(self.client.get(path).status_code, status)
            self.assertEqual(
                self.send("draft", 1, body="Forbidden").status_code, status
            )
        self.assertFalse(Note.objects.exists())
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(
            client.post(self.url + "complete/", self.confirm).status_code, 403
        )

    def test_atomic_writes(self):
        with (
            patch("clinos.care.audit", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            self.send("vitals", 0, pulse=80, temperature=37)
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.revision, 0)
        self.assertFalse(Observation.objects.exists())


@skipUnlessDBFeature("has_select_for_update")
class ConcurrentSubmissions(TransactionTestCase):
    def setUp(self):
        facility = clinic()
        self.doctor = assign("doctor", facility)
        self.patient = Patient.objects.create(
            name="Test Visit",
            facility=facility,
            birth_date="1984-05-07",
            author=self.doctor,
        )
        self.clients = [Client(), Client()]
        for client in self.clients:
            client.force_login(self.doctor)

    def race(self, url, data):
        barrier = Barrier(2, timeout=10)

        def submit(client):
            try:
                barrier.wait()
                return client.post(
                    url, {"confirm": self.patient.mrn, **data}
                ).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as workers:
            return sorted(workers.map(submit, self.clients))

    def test_registration_race(self):
        results = self.race(
            "/patients/new/", {"name": "Duplicate Example", "birth_date": "1990-05-06"}
        )
        self.assertEqual(results, [200, 302])
        self.assertEqual(Patient.objects.filter(name="Duplicate Example").count(), 1)
        self.assertEqual(Audit.objects.filter(action="patient.create").count(), 1)

    def test_walk_in_race(self):
        url = f"/patients/{self.patient.pk}/encounters/new/"
        submission = self.clients[0].get(url).context["form"].initial["submission"]
        self.assertEqual(
            self.race(url, {"reason": "Example", "submission": submission}), [302, 302]
        )
        self.assertEqual(Encounter.objects.count(), 1)
        self.assertEqual(Audit.objects.filter(action="encounter.create").count(), 1)

    def test_chart_race(self):
        visit = Encounter.objects.create(
            patient=self.patient, author=self.doctor, reason="Concurrent"
        )
        results = self.race(
            f"/encounters/{visit.pk}/draft/", {"body": "Concurrent save", "revision": 0}
        )
        self.assertEqual(results, [302, 409])
        self.assertEqual(Note.objects.count(), 1)
        self.assertEqual(Audit.objects.filter(action="note.draft").count(), 1)

    def test_booking_race(self):
        slot = (timezone.localdate() + dt.timedelta(days=1)).isoformat() + "T10:00"
        results = self.race(
            f"/patients/{self.patient.pk}/book/",
            {"starts": slot, "clinician": self.doctor.pk},
        )
        self.assertEqual(results, [200, 302])
        self.assertEqual(Appointment.objects.count(), 1)

    def test_arrival_race(self):
        item = Appointment.objects.create(
            patient=self.patient,
            clinician=self.doctor,
            starts=timezone.now(),
            author=self.doctor,
        )
        url = f"/appointments/{item.pk}/"
        self.assertEqual(self.race(url + "check-in/", {}), [302, 409])
        self.assertEqual(self.race(url + "start/", {"reason": "Arrival"}), [302, 409])
        self.assertEqual(Encounter.objects.count(), 1)
        self.assertEqual(Audit.objects.filter(action="appointment.check-in").count(), 1)

    def test_correction_race(self):
        from .models import Correction

        visit = Encounter.objects.create(
            patient=self.patient, author=self.doctor, reason="Review"
        )
        obs = Observation.objects.create(
            encounter=visit, author=self.doctor, kind="pulse", value=80
        )
        results = self.race(
            f"/encounters/{visit.pk}/observations/{obs.pk}/replace/",
            {"revision": 0, "pulse": 82, "reason": "Transcription"},
        )
        self.assertEqual(results, [302, 409])
        self.assertEqual(Correction.objects.count(), 1)
        self.assertEqual(Observation.objects.count(), 2)

    def test_patient_history_race(self):
        from .models import Allergy

        visits = [
            Encounter.objects.create(
                patient=self.patient, author=self.doctor, reason="History"
            )
            for _ in self.clients
        ]
        barrier = Barrier(2, timeout=10)

        def submit(index):
            try:
                barrier.wait()
                return (
                    self.clients[index]
                    .post(
                        f"/encounters/{visits[index].pk}/history/allergy/",
                        {
                            "name": "Example",
                            "reaction": "Synthetic",
                            "verification": "reported",
                            "severity": "unknown",
                            "confirm": self.patient.mrn,
                            "revision": 0,
                            "history_revision": 0,
                        },
                    )
                    .status_code
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertEqual(sorted(workers.map(submit, range(2))), [302, 409])
        self.assertEqual(Allergy.objects.count(), 1)
        self.assertEqual(
            sorted(Encounter.objects.values_list("revision", flat=True)), [0, 1]
        )

    def test_report_review_race(self):
        from .models import Report, Request

        visit = Encounter.objects.create(
            patient=self.patient, author=self.doctor, reason="Review"
        )
        order = Request.objects.create(
            encounter=visit,
            author=self.doctor,
            owner=self.doctor,
            title="Synthetic",
            priority="routine",
            indication="Demo",
            due=timezone.localdate(),
            kind="lab",
        )
        report = Report.objects.create(
            order=order,
            author=self.doctor,
            source="Demo",
            findings="Sample",
            version=1,
            status="preliminary",
            flag="critical",
        )
        results = self.race(
            f"/encounters/{visit.pk}/work/ack/{report.pk}/",
            {"revision": 0, "review": "Follow up", "verified": True},
        )
        self.assertEqual(results, [302, 409])
        self.assertEqual(
            Audit.objects.filter(action="coordination.ack", target=report.pk).count(), 1
        )
