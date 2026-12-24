# Initial hazard register

All entries await independent clinical review. No clinical go-live is authorized.

| Hazard and cause | Potential harm | Mitigation and verification | Remaining exposure |
|---|---|---|---|
| Wrong profile selected by name | Misattributed care | Sticky identity, MRN re-entry and mismatch test | Copying from wrong chart can still pass |
| Duplicate registration or namesakes | Fragmented or blocked chart | Facility lock on PostgreSQL, name and birth date check, simultaneous registration test | SQLite concurrency, Unicode variants and true namesakes need manual resolution |
| Interrupted save or repeated submission | Missing or duplicate encounter | Signed walk-in submission ID, atomic writes and retry tests | Independently opened forms can still create separate encounters. No offline recovery |
| Unauthorized entry or unclear author | Unreliable record | Role checks, author and time, boundary tests | Stolen sessions and mutable usernames |
| Open encounter mistaken for complete documentation | Missing context or unsafe decision | Explicit in-progress state and synthetic warning, training walkthrough | Completion does not require all outstanding results to arrive. Review the worklist separately. |
| Downtime or data loss | Delayed access | Local persistence and backup procedure | Restore drill and downtime workflow pending |
| Wrong slot or duplicate arrival | Missed or duplicate care | Patient and clinician slot constraints, state checks and PostgreSQL races | No practitioner availability or schedule overrides. Previous-day arrivals require review. |
| Stale note or silent revision | Lost or misattributed findings | Conditional updates, draft-author signing, full history and amendment reason tested in chart lifecycle | Broad facility access and no identity reauthentication. Concurrent edits can require re-entry. |
| Premature closure | Missing measurements | Signed note prerequisite and irreversible confirmation tested in browser | No checklist of required measurements or reopening process |
| Incorrect units or mismatched pressure pair | Incorrect interpretation | Fixed UCUM units, bounds, paired validation and R4 round trips | Synthetic bounds may reject genuine extremes. External copies may retain a withdrawn result. No independent terminology review. |
| Missing or stale allergy information | Inappropriate medication use | Explicit unknown state, manual review, patient-wide revision check and cross-visit regression | Incomplete history, separate duplicate records, no automated allergy or interaction screening |
| Unverified dose or ambiguous directions | Medication error | All prescription fields required, originator-only signing, separate review step and pending-draft completion block | Free-text instructions and unverified authority. Invalid for clinical use or dispensing. |
| Wrong problem or medication status | Incorrect assessment of current history | Source, status, end reason and author retained. Test current and historical entries. | No automatic reconciliation or terminology validation |
| Correction arrives after use | An obsolete result influences a note or external consumer | Suppress withdrawn quantities in exports and retain provenance. Test paired replacement and concurrent writes. | No downstream alert, automatic amendments or external recall |
| Incomplete structured note | Missing clinical context | Require all four SOAP sections and preserve previous signed snapshots | Presence does not establish clinical adequacy |
| Critical report overlooked | Delayed review | Worklist prioritizes current manually flagged critical reports. Each new version requires acknowledgment. Lifecycle and race tests cover stale review. | No push alerts, escalation or on-call routing. Superseded reports leave the queue and need manual history review. |
| Receipt confused with acknowledgment | Unreviewed findings | Separate request completion, report state and acknowledgment fields. Print view shows outstanding acknowledgment. | Review does not prove patient contact or follow-up completion. |
| Wrong document or obsolete summary | Incorrect interpretation or disclosure | MRN checks, scoped private reads, withdrawal, timestamps and omission of superseded reports and drafts | No automatic recall of downloads or printed copies. Recheck the chart before use. |
| Unrouted referral or task | Missed care | Named clinician, deadline, overdue display, recorded outcome and worklist | No external transmission, guaranteed coverage, reminders or reassignment |
