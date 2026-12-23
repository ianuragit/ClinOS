# Application API v1

See [OpenAPI](openapi.yaml). Log in at /login/ using the same-origin Django form with CSRF token. Only clinicians can use these GET endpoints. Use the patient UUID from the profile URL or the encounter UUID under Encounter ID. With that profile open, a same-origin client can request the matching record as follows.

```js
const response = await fetch("/api/v1" + location.pathname)
if (!response.ok) throw new Error(String(response.status))
const patient = await response.json()
```

Avoid storing responses or printing identifiers to logs. Missing authentication returns 401, disallowed roles 403 and absent or out-of-scope UUIDs 404. Malformed routes can produce an HTML 404. Session expiry requires login. No API list, search or write operations exist. Breaking changes require a new API version and published migration notes.

## Encounter and vital sign reads

GET /api/v1/encounters/{id}/ now includes completed (timestamp or null) and observation_ids (newest first). GET /api/v1/observations/{id}/ returns a reading or its withdrawal status. For final and corrected readings, use effective for measurement time and created for entry time. Its value is a decimal string in the supplied UCUM unit. For pressure, value is systolic and diastolic contains the paired integer. Other readings have a null diastolic. Context is optional free text returned as an empty string when omitted.

Use GET /fhir/r4/Observation/{id} for the equivalent [FHIR resource](../interoperability/fhir-mappings.md). No appointment or note content is exposed through these APIs.

### Correction handling

Check status before consuming values. The current encounter list omits withdrawn IDs. A direct authorized read of a withdrawn UUID returns HTTP 200 with status entered-in-error and replacement_id (nullable). It omits value, diastolic, unit and context. Invalidate previously stored values and re-read any replacement, which can itself be withdrawn. Clients assuming every 200 response has a measurement must update before using correction workflows. Diagnoses, allergies, medication history and signed prescription records have separate [FHIR reads](../interoperability/fhir-mappings.md). SOAP notes remain outside both APIs.

## Additional R4 reads

See the [R4 mapping table](../interoperability/fhir-mappings.md) for the eight additional resource types. The application REST endpoints are unchanged. Authenticated browser routes include /worklist/, /documents/{uuid}/download/ and /encounters/{uuid}/summary/. The summary is HTML with browser print support. There is no unauthenticated export or server-side PDF endpoint.
