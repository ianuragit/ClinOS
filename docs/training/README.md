# Two-person simulation

Use the [workflow](../user-guide/README.md) with a receptionist and a clinician. Register River Demo, born 1999-06-15. Verify that reception cannot see encounter content. Have the clinician attempt to submit a different MRN. Confirm no entry was added. Repeat with the correct number and a reason of Routine review. Reload and check for exactly one encounter.

Have an auditor match creation and read events by UUID and actor without seeing the reason. Discuss the response to duplicate identities, an interrupted save and account lockout. Record problems with synthetic examples only. This exercise does not establish clinical competence or safety.

## Scheduled visit exercise

1. Have reception book a fictional patient for a future half hour. Try the same slot with another patient and the same clinician. Expect a conflict and exactly one active booking.
2. On the scheduled day, confirm arrival and check that the queue shows the patient. Verify that reception cannot start a visit. Have the assigned clinician start it and confirm the queue entry disappears.
3. Enter only one blood pressure value and check rejection. Then enter synthetic 122/79 mmHg and 36.5 °C with context. Confirm two observations with separate IDs. Read the blood pressure ID through FHIR and check both components.
4. Save a fictional note. Edit it in two tabs. Save in one, then submit the older tab. Expect a conflict. Review the latest draft, sign and complete the encounter.
5. Amend the note with an explanation. Verify the original signed version remains readable, vital sign entry is unavailable, and the appointment stays completed.
6. Ask an auditor to verify booking, arrival, creation, measurement, signing, completion and amendment events without exposing note bodies.

## Clinical history and correction exercise

Use a fictional record in two open encounters. Record a provisional problem, a reported allergy and a current medication. Verify the profile displays all three for a clinician and hides them from reception.

1. Draft a fictional prescription. Keep the review form open. In the other encounter record an additional allergy. Submit the old review and expect a conflict. Reopen it, confirm the new history is visible and sign. Check that reported medication use has not changed.
2. Record a synthetic pulse of 74. Create a SOAP draft, sign and complete the encounter. Replace the pulse with 76 and enter a transcription correction reason. Confirm the original is withdrawn and the corrected reading retains the event time.
3. Amend the plan and verify both note versions. Cancel the signed prescription. Verify the cancellation reason and absence of external delivery. Inspect the audit log for corresponding actions.

## Orders through review

1. Create synthetic laboratory and radiology requests with different due dates. Confirm they appear on the facility worklist and are inaccessible to reception.
2. Enter a preliminary report with a fictional critical flag. Verify its priority, then enter a final version. Review the current version and document next steps. Correct the report and confirm the previous acknowledgment remains visible only with its original version.
3. Record a referral and follow-up. Complete the referral with an outcome. Check that the follow-up remains open. Do not send real requests.
4. Import a synthetic UTF-8 letter. Check private download, then withdraw the letter. Confirm direct download fails.
5. Open the printable summary. Verify patient identity, latest report, review state and outstanding follow-up. Check that drafts, earlier findings and the withdrawn letter are omitted.
