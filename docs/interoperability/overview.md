# Interoperability

GET /fhir/r4/metadata returns a draft CapabilityStatement for authenticated clinicians. Use the same login and UUIDs as the [application API](../api/README.md). FHIR responses use application/fhir+json. Matched read routes use OperationOutcome for login, role and missing-record errors. Framework errors outside those routes can use HTML.

[Mappings](fhir-mappings.md) are validated using fhir.resources 6.1.0 targeting 4.0.1, with round-trip parsing and explicit subject, reason, identity, end time, measurement, coding and unit checks in tests. Model validation is partial. No official validator run, terminology service validation, national profile conformance or external interoperability testing has occurred.
