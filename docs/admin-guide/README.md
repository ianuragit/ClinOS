# Demo administration

The initial owner is a Django superuser. The demo command explicitly grants a clinician assignment. Superuser status alone confers no record access in the web app. There is no web admin. Restrict shell and database access to trusted operators.

After seeding, use `docker compose exec web python manage.py addstaff desk reception` or replace the final arguments with `review auditor`. This command requires one facility. Use `docker compose exec web python manage.py changepassword clinician` for a local password reset. Passwords must have at least 12 characters. Five failures by username or IP can trigger a 15-minute lockout, including for users sharing an address.

| Assignment | Access |
|---|---|
| Reception | Register, search, view demographics, schedule, check in and cancel appointments |
| Clinician | Reception functions, start assigned visits, walk-ins, charting, signing, amendments, completion, API and FHIR reads |
| Auditor | Latest 100 events in assigned facility at the home page |

Deactivate departed accounts promptly via trusted Django shell by setting is_active to False and saving. Keep users for provenance. Run `python manage.py clearsessions` periodically. CLI account changes require separate operator records.

## Scheduling and chart access

Set CLINOS_TIME_ZONE to a valid IANA zone before booking. It defaults to UTC for the entire installation. Changing it later changes displayed dates and check-in eligibility. There are no working-hours rules, reminders or practitioner reassignment controls. Cancel and rebook queued appointments if an assigned clinician is unavailable.

Only the assigned clinician may start a scheduled visit. Once started, any clinician at the facility can add measurements, save drafts, complete a signed encounter or sign an amendment. Only the latest draft author can sign that draft. Confirm these demo policies with clinical leadership before considering wider use. Staff usernames appear in FHIR performer display fields.

## Clinical history permissions

The clinician role grants chart-wide history access within a facility. Only the originating clinician can sign a prescription draft. Any clinician in the facility can cancel a prescription with a reason and correct readings in their source encounter. Reception and audit roles cannot read these clinical contents. These demo permissions require local review. Do not interpret a clinician assignment as prescribing authority.

## Managing the worklist

Assign requests to active clinicians at the same facility. Review outstanding work before disabling an account. All facility clinicians can review the shared queue and complete work. The assigned owner remains visible if an account is disabled. Arrange coverage outside the demo. No automated escalation, reminder, reallocation, laboratory connection or referral routing is configured.

Document import accepts plain text only. Treat downloaded files, PDFs and printouts as sensitive. Do not enable public file hosting. Audit events show reads, changes, review and summary generation, without confirming downstream delivery.
