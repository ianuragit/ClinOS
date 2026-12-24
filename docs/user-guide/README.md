# From check-in to completed visit

Use only synthetic records. Verify the facility in the header. Search **Patients** by name fragment or full medical record number (MRN). Compare the name, birth date and MRN with the expected identity before every write. Stop if details conflict. If a patient is missing, use **Register patient**. Investigate duplicate warnings before continuing.

## Book and check in

1. From the profile choose **Schedule appointment**, select an active clinician at this facility and a future start time on the hour or half hour. Each booking occupies 30 minutes. The form shows the clinic time zone. Confirm the MRN.
2. Open **Schedule** and use **View day** to list that date. A patient and clinician can each have only one active booking in a slot. To change a booking, cancel it with MRN confirmation and book again. Cancellation remains in the history. The replacement slot is not reserved.
3. On the appointment day, choose **Check in**, confirm the patient and verify arrival in **Waiting room**. The queue shows all waiting patients, including earlier days, in arrival order regardless of the selected schedule date.
4. The assigned clinician selects **Start scheduled encounter**, verifies the MRN and enters the reason. For a walk-in without an appointment, use **New encounter** on the profile and then **Open chart**. A walk-in does not remove a patient from the queue.

## Record measurements

Select **Record vital signs** in an open chart. Enter current measurements in the displayed units and leave unmeasured fields blank. Record context such as posture when relevant. Blood pressure needs both values with systolic above diastolic. Review units and values before confirming.

Each save adds final readings with author and save time. See the [measurement table](../interoperability/fhir-mappings.md) for supported precision and input bounds. There is no interpretation or backdating. To withdraw a reading, follow the correction procedure below. Adding a separate measurement leaves the earlier one active.

## Document and complete

1. Choose **Write draft**, enter the note and select **Save draft**. **Edit draft** creates a new version. Other clinicians at the facility can review and revise drafts.
2. The latest draft author selects **Review and sign**. Read the exact text, confirm the MRN and select **Sign note**. This records an authenticated attestation. It does not provide a verified legal or cryptographic signature.
3. Review the readings and signed note. Choose **Complete encounter**, verify the patient and confirm. The linked appointment becomes completed. A completed encounter cannot be reopened or receive new measurements.
4. To correct a signed note before or after completion, choose **Amend note**, enter the complete revised text, explain why and choose **Sign amendment**. The latest text appears first. Expand **Previous versions** to inspect earlier drafts, signatures and amendments.

If a concurrent change is reported, reopen the chart and reconcile it before resubmitting. Unsaved form text may be lost. After any interruption check the profile before repeating a write. There is no offline queue. Sign out on shared devices.

## Patient history

Clinicians can read the facility-wide patient history from the profile or any chart. The lists show current information even when viewing an old encounter. Follow **Source encounter** for attribution. Use an open encounter to add or change the following records. Confirm the MRN on each form.

- **Add diagnosis** records a provisional or confirmed problem. Optionally provide onset, clinical narrative and a code together with its coding system and version. Codes are entered manually. Use **Resolve diagnosis** and supply the reason to end an active problem.
- **Record allergy** captures an allergen, reaction, severity and whether it was reported or confirmed. An empty list means unknown. **Inactivate allergy** retains the entry and reason.
- **Record medication** captures reported use, instructions, information source and optional dates. A stop date records past use. Use **Discontinue medication** to end current use today. Check the list directly with the patient.

## Prescription simulation

Use fictional products only. These records have no legal or dispensing validity. The app provides no dosing, interaction or allergy assessment.

1. Select **Draft prescription**. Review allergies, reported medication history and existing prescription records. Enter all product, strength, dose, route, frequency, duration, quantity and instruction fields manually.
2. From the originating encounter the draft author selects **Review prescription**, checks the saved instructions and history, acknowledges review and confirms the MRN. If history changed, reopen and repeat review.
3. Select **Sign demo prescription**. This does not transmit anything or mark the product as taken. Resolve every pending draft before completing the visit.
4. Use **Cancel prescription** with a reason for an erroneous draft or signed entry. Start a fresh draft for changes. Cancellation remains possible after completion. It cannot recall external copies.

## Structured documentation

Choose **Write SOAP note** before the first draft. Complete Subjective, Objective, Assessment and Plan, then save. The format is fixed for that encounter. Review all sections before signing. Amendments use the same four fields and require a reason. Updating the note does not automatically change diagnoses or prescriptions.

## Correct a measurement

In the original encounter, including a completed one, select **Correct reading** to replace an erroneous value or **Mark entered in error** to withdraw it without replacement. Verify the patient, timestamp and unit. Give a reason and confirm the MRN. Re-enter both values for blood pressure. A replacement retains the original measurement time. Use a new measurement for a later event.

Expand **Entered in error** for the withdrawn value, reason and author. Check the replacement and review any documentation that relied on the old measurement. Signed notes and external copies do not update automatically.

## Diagnostic orders and reports

From an open chart choose **Order lab test** or **Order imaging**. Enter the requested service, indication, priority, destination if known, due date and responsible facility clinician. Verify identity and confirm the MRN. Orders are local records. Nothing is sent to a laboratory, scanner or outside provider.

1. Use **Worklist** to find open requests across the facility. The earliest due dates appear first. Select **Open chart** and verify the patient and order. Cancel an unreported order with a reason if needed.
2. Choose **Record result**. Transcribe the reporting service, findings and supplied flag. Mark the report preliminary or final. ClinOS does not interpret results. Preliminary reports leave the order open. Final reports complete the request even when acknowledgment is pending.
3. Open **Worklist** and select **Review result**. Critical flags appear first. Review the source, version and findings. Enter your assessment and next steps, confirm review and submit. Viewing a report alone does not acknowledge it.
4. When a replacement arrives, add the next preliminary or final version, or use **Correct report** after finalization and explain the correction. Previous reports remain available on the chart. Each new version needs a fresh acknowledgment. Check earlier versions for outstanding concerns.
5. Record follow-up actions separately. Completing an encounter does not clear pending results. The demo sends no alerts, notifications or escalations. Never rely on it for urgent care.

## Follow-ups and referrals

Select **Create referral** or **Add follow-up** on the originating chart. Specify a responsible clinician, due date, priority and reason. A referral requires a destination. Use **Worklist** to track overdue items. Choose **Complete request** and record the outcome, or cancel with a reason. These records neither book appointments nor send referral letters. They can be added after encounter completion.

## Clinical text documents

Use **Add document** to save a letter, report, demonstration certificate or other clinical text. Supply title, author or source and document date. Enter text or choose one UTF-8 .txt file up to 50,000 bytes. Uploaded content becomes plain text. Original file metadata is discarded. Images, PDFs and office attachments are unsupported. Importing a report does not replace the diagnostic result and acknowledgment workflow.

Use **Read document** to view text or **Download text** for a private copy. To correct a document, withdraw it with a reason and create a new entry. Withdrawal hides its body and blocks subsequent downloads. Existing copies cannot be recalled.

## Printable summary

Open **Printable summary** and verify the patient, visit and generation time. Use **Print summary** for browser printing or Save as PDF. The summary includes current active allergies, encounter diagnoses, current readings, latest signed note, signed uncancelled encounter prescriptions, requests, current reports and a document index. It excludes drafts, withdrawn values, earlier report versions and document bodies. It is generated on demand and can change after corrections. Secure all copies separately.
