"""Run explicitly with python manage.py test clinos.browser."""

import datetime as dt
import os
import secrets

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.utils import timezone
from playwright.sync_api import expect, sync_playwright

from .models import Appointment, Audit, Patient
from .tests import assign, clinic


class Workflow(StaticLiveServerTestCase):
    def test_clinician(self):
        password = secrets.token_urlsafe(24)
        assign("staff", clinic(), password=password)
        with sync_playwright() as api:
            browser = api.chromium.launch(executable_path=os.getenv("CHROMIUM"))
            page = browser.new_page()
            page.set_default_timeout(6000)
            page.goto(self.live_server_url)
            expect(page.get_by_role("heading")).to_have_text("Welcome back")
            page.get_by_label("Username").fill("staff")
            page.locator("#id_password").fill(password)
            page.get_by_role("button", name="Sign in").click()
            page.get_by_text("+ Register patient").click()
            page.get_by_label("Full name").fill("River Demo")
            page.get_by_label("Date of birth").fill("1999-06-15")
            page.get_by_role("button", name="Register patient").click()
            mrn = page.locator(".identity code").inner_text()
            page.get_by_text("← Patients").click()
            page.set_viewport_size({"width": 375, "height": 810})
            page.get_by_role("searchbox").fill(mrn)
            page.get_by_role("button", name="Search").click()
            page.get_by_text("River Demo").click()
            page.get_by_text("+ New encounter").click()
            page.get_by_label("Reason for visit").fill("Routine review")
            page.get_by_label("Confirm patient").fill(mrn)
            page.get_by_role("button", name="Start encounter").click()
            expect(page.get_by_text("Routine review")).to_be_visible()
            page.reload()
            expect(page.get_by_text("Routine review")).to_be_visible()
            self.assertTrue(
                page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            )
            page.get_by_text("Sign out").click()
            expect(page.get_by_role("heading")).to_have_text("Welcome back")
            browser.close()
        self.assertTrue(Audit.objects.filter(action="logout").exists())

    def test_scheduled_care(self):
        password = secrets.token_urlsafe(24)
        facility = clinic()
        doctor = assign("doctor", facility, password=password)
        patient = Patient.objects.create(
            facility=facility, author=doctor, name="Sasha Demo", birth_date="1986-03-06"
        )
        Appointment.objects.create(
            author=doctor,
            patient=patient,
            clinician=doctor,
            starts=timezone.now().replace(minute=0, second=0, microsecond=0),
        )
        tomorrow = (timezone.localdate() + dt.timedelta(days=1)).isoformat()
        with sync_playwright() as api:
            browser = api.chromium.launch(executable_path=os.getenv("CHROMIUM"))
            page = browser.new_page()
            page.set_default_timeout(8000)

            def link(text):
                page.get_by_role("link", name=text, exact=True).click()

            def confirm(text):
                page.get_by_label("Confirm patient").fill(patient.mrn)
                page.get_by_role("button", name=text, exact=True).click()

            page.goto(self.live_server_url)
            page.get_by_label("Username").fill("doctor")
            page.locator("#id_password").fill(password)
            page.get_by_role("button", name="Sign in").click()
            page.get_by_text(patient.name).click()
            link("Schedule appointment")
            page.get_by_label("Clinician").select_option(label="doctor")
            page.get_by_label("Start time").fill(tomorrow + "T10:30")
            confirm("Schedule appointment")
            expect(page.get_by_text(tomorrow + " 10:30")).to_be_visible()
            link("Schedule")
            page.get_by_label("Date").fill(tomorrow)
            page.get_by_role("button", name="View day").click()
            link("Cancel appointment")
            confirm("Cancel appointment")
            expect(page.get_by_text("Cancelled")).to_be_visible()
            link("Check in")
            confirm("Check in")
            link("Schedule")
            page.get_by_role("link", name="Start scheduled encounter").first.click()
            page.get_by_label("Reason for visit").fill("Synthetic review")
            confirm("Start scheduled encounter")
            page.set_viewport_size({"width": 375, "height": 812})
            link("Record vital signs")
            page.get_by_label("Systolic pressure").fill("122")
            page.get_by_label("Diastolic pressure").fill("79")
            page.get_by_label("Body temperature").fill("36.5")
            confirm("Record vital signs")
            expect(page.get_by_text("122/79 mmHg")).to_be_visible()
            link("Write draft")
            page.get_by_label("Clinical note").fill("Example draft")
            confirm("Save draft")
            link("Edit draft")
            page.get_by_label("Clinical note").fill("Reviewed note")
            confirm("Save draft")
            link("Review and sign")
            confirm("Sign note")
            link("Complete encounter")
            confirm("Complete encounter")
            expect(page.get_by_text("Completed", exact=False)).to_be_visible()
            link("Amend note")
            page.get_by_label("Clinical note").fill("Amended text")
            page.get_by_label("Reason for amendment").fill("Correction")
            confirm("Sign amendment")
            page.reload()
            expect(page.get_by_text("Amended text")).to_be_visible()
            page.get_by_text("Previous versions").click()
            expect(page.get_by_text("Signed · Version 3")).to_be_visible()
            self.assertTrue(
                page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            )
            browser.close()

    def test_clinical_history(self):
        from .models import Encounter

        password = secrets.token_urlsafe(24)
        facility = clinic()
        doctor = assign("doctor", facility, password=password)
        patient = Patient.objects.create(
            facility=facility,
            author=doctor,
            name="River Sample",
            birth_date="1998-08-01",
        )
        visit = Encounter.objects.create(
            author=doctor, patient=patient, reason="Demo visit"
        )
        with sync_playwright() as api:
            browser = api.chromium.launch(executable_path=os.getenv("CHROMIUM"))
            page = browser.new_page()
            page.set_default_timeout(8000)

            def link(text):
                page.get_by_role("link", name=text, exact=True).click()

            def save(text):
                page.get_by_label("Confirm patient").fill(patient.mrn)
                page.get_by_role("button", name=text, exact=True).click()

            def fill(**data):
                for key, value in data.items():
                    page.locator(f"#id_{key}").fill(value)

            page.goto(self.live_server_url)
            fill(username="doctor", password=password)
            page.get_by_role("button", name="Sign in").click()
            page.get_by_text(patient.name).click()
            link("Open chart")
            link("Add diagnosis")
            fill(name="Example problem", code="XYZ", system="Local demo")
            page.get_by_label("Verification").select_option("provisional")
            save("Add diagnosis")
            link("Record allergy")
            fill(name="Demo allergen", reaction="Reported rash")
            page.get_by_label("Verification").select_option("reported")
            page.get_by_label("Severity").select_option("unknown")
            save("Record allergy")
            link("Record medication")
            fill(name="Example medication", instructions="Reported instructions")
            page.get_by_label("Source").select_option("patient")
            save("Record medication")
            page.set_viewport_size({"width": 375, "height": 812})
            link("Draft prescription")
            expect(page.get_by_text("Demo allergen")).to_be_visible()
            fill(
                name="Fictional product",
                strength="Test strength",
                dose="Test dose",
                route="Test route",
                frequency="Test frequency",
                duration="Test duration",
                quantity="Test amount",
                instructions="Simulation only",
            )
            save("Draft prescription")
            link("Review prescription")
            expect(page.get_by_text("Example medication")).to_be_visible()
            page.get_by_role("checkbox").check()
            save("Sign demo prescription")
            expect(page.get_by_text("Signed · Demo only")).to_be_visible()
            link("Record vital signs")
            fill(pulse="74")
            save("Record vital signs")
            link("Correct reading")
            fill(pulse="76", reason="Transcription error")
            save("Replace reading")
            expect(page.get_by_text("76 beats/min")).to_be_visible()
            link("Write SOAP note")
            fill(
                subjective="Report",
                objective="Observation",
                assessment="Assessment text",
                plan="Follow-up demo",
            )
            save("Save SOAP draft")
            link("Review and sign")
            save("Sign note")
            link("Complete encounter")
            save("Complete encounter")
            link("Cancel prescription")
            fill(reason="Exercise complete")
            save("Cancel prescription")
            page.reload()
            expect(page.get_by_text("Follow-up demo").first).to_be_visible()
            expect(page.get_by_text("Cancelled", exact=True)).to_be_visible()
            self.assertTrue(
                page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            )
            browser.close()
        visit.refresh_from_db()
        self.assertIsNotNone(visit.completed)

    def test_coordination(self):
        from .models import Encounter

        password = secrets.token_urlsafe(24)
        site = clinic()
        doctor = assign("reviewer", site, password=password)
        patient = Patient.objects.create(
            facility=site, author=doctor, name="Taylor Demo", birth_date="1990-04-10"
        )
        visit = Encounter.objects.create(
            patient=patient, author=doctor, reason="Care coordination"
        )
        with sync_playwright() as api:
            browser = api.chromium.launch(executable_path=os.getenv("CHROMIUM"))
            page = browser.new_page()
            page.set_default_timeout(8000)

            def link(name):
                page.get_by_role("link", name=name, exact=True).click()

            def fill(**data):
                for key, value in data.items():
                    page.locator("#id_" + key).fill(value)

            def save(name):
                fill(confirm=patient.mrn)
                page.get_by_role("button", name=name, exact=True).click()

            def order(label, name):
                link(label)
                fill(
                    title=name,
                    indication="Demo indication",
                    due=timezone.localdate().isoformat(),
                    destination="Example clinic",
                )
                page.locator("#id_priority").select_option("urgent")
                save(label)

            page.goto(self.live_server_url)
            fill(username="reviewer", password=password)
            page.get_by_role("button", name="Sign in").click()
            page.get_by_text(patient.name).click()
            link("Open chart")
            order("Order lab test", "Example panel")
            link("Record result")
            fill(source="Example lab", findings="Initial report")
            page.locator("#id_status").select_option("final")
            page.locator("#id_flag").select_option("critical")
            save("Record result")
            link("Worklist")
            expect(page.get_by_text("Critical", exact=True)).to_be_visible()
            link("Review result")
            fill(review="Reviewed in simulation")
            page.get_by_role("checkbox").check()
            save("Acknowledge result")
            expect(page.get_by_text("Reviewed in simulation")).to_be_visible()
            link("Correct report")
            fill(
                source="Example lab", findings="Updated report", reason="Clarification"
            )
            page.locator("#id_flag").select_option("abnormal")
            save("Record result")
            expect(page.get_by_text("Awaiting acknowledgment")).to_be_visible()
            order("Order imaging", "Example scan")
            page.set_viewport_size({"width": 375, "height": 812})
            order("Create referral", "Example consultation")
            link("Complete request")
            fill(outcome="Consultation complete")
            save("Complete request")
            order("Add follow-up", "Review later")
            link("Add document")
            fill(
                title="Example letter",
                source="Demo author",
                date=timezone.localdate().isoformat(),
            )
            page.locator("#id_category").select_option("letter")
            page.locator("#id_upload").set_input_files(
                {
                    "name": "demo.txt",
                    "mimeType": "text/plain",
                    "buffer": b"Example body",
                }
            )
            save("Save document")
            link_text = page.get_by_text("Read document", exact=True)
            link_text.click()
            expect(page.get_by_text("Example body")).to_be_visible()
            self.assertTrue(
                page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            )
            link("Printable summary")
            expect(page.get_by_text("Updated report")).to_be_visible()
            expect(page.get_by_text("Initial report")).to_have_count(0)
            expect(page.get_by_text("Example letter", exact=False)).to_be_visible()
            page.emulate_media(media="print")
            expect(page.locator("#print")).to_be_hidden()
            expect(page.get_by_text(patient.name, exact=True)).to_be_visible()
            pdf = page.pdf(format="A4")
            self.assertTrue(pdf.startswith(b"%PDF"))
            self.assertGreater(len(pdf), 5000)
            browser.close()
        self.assertTrue(
            Audit.objects.filter(action="summary.read", target=visit.pk).exists()
        )
