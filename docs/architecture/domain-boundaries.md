# Domain boundaries

Within clinos, models owns relational state. policy resolves authenticated assignments and records actions. views binds HTTP methods and role gates. forms validates demographics and patient confirmation. records scopes queries and commits clinical writes. fhir maps retrieved objects without direct database access.

Every new clinical entry point must go through the same role gate and scoped operations. The ORM and management shell are trusted operator interfaces. They can bypass application policy. Restrict access and review changes separately. workflow binds scheduling and chart routes. care validates state changes and commits them alongside audit events. vitals defines input precision, units and LOINC codes. New measurement types require checks in both forms and the FHIR converter.

history provides patient-wide queries, list transitions, prescription review and observation corrections. history_forms validates dates, required fields and correction inputs. care owns the common encounter revision check and SOAP note lifecycle. The workflow controller scopes all targets to the selected patient or original encounter before calling those operations.

coordination owns form validation and atomic request, report, review and document changes. worklist enforces clinician access and encounter scope for forms, the facility queue, downloads and summaries. exchange builds the additional R4 representations from authorized rows. No background notifications or external services participate in these transactions.
