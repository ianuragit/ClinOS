# Global edition • outpatient workflow

A small outpatient facility must be able to run without other ecosystem products or a national ID. A receptionist records a fictional patient once. A clinician retrieves that patient and documents and completes a traceable visit. Auditors inspect access without reading clinical content.

Acceptance requires persistence after reload, a wrong-MRN rejection, denial across facilities including within one organization, restricted API reads and validated R4 output. Backend cases live in clinos/tests.py and clinos/test_care.py and the browser journey in clinos/browser.py. See [remaining work](../../ROADMAP.md). The [vision](../../PRODUCT_VISION.md) is a planning input, not a feature inventory.

## Clinical history milestone

Clinicians need a shared problem, allergy and medication history across visits, a structured note option and traceable measurement corrections. Simulated prescription drafts require human review of current history before signature. Acceptance includes stale review rejection, preserved signed SOAP versions, withdrawal without leaking invalid measurement values in current exports, and role and patient isolation. See clinos/test_history.py and the scheduled and clinical browser exercises.

## Coordination milestone

Clinicians must track laboratory and imaging requests through result receipt, review and correction without external systems. Each replacement requires fresh review. A shared facility queue tracks responsible staff and due dates for referrals and follow-ups. Private clinical text and an on-demand printable summary support encounter review. Tests in clinos/test_coordination.py, clinos/test_care.py and clinos/browser.py cover versioning, clinical role restrictions, file handling, concurrent acknowledgment, R4 output and PDF generation.
