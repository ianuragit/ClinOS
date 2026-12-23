# Reference review

A bounded review of upstream project documentation informed these choices. No upstream app code was imported.

| Source | Lesson applied |
|---|---|
| [OpenMRS Core](https://github.com/openmrs/openmrs-core#readme) describes an extensible platform and modules | Keep clinical workflows independent from external adapters. Defer a plugin runtime until contracts stabilize. |
| [Bahmni Docker](https://github.com/Bahmni/bahmni-docker#readme) documents deployment profiles | Start with one Compose topology and a separate lightweight developer database. |
| [OpenEMR](https://github.com/openemr/openemr#readme) covers scheduling, practice management and separate API documentation | Publish the supported API subset early and sequence scheduling separately. |

R4 structural checks use the installed fhir.resources models. Verify the official [R4 specification](https://hl7.org/fhir/R4/) and profiles with an independent validator before integration. Broader usability comparisons, implementer interviews and jurisdiction review are pending.
