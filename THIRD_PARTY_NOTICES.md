# Dependency inventory

Initial review of installed Python package metadata for requirements.txt follows. Retain original license texts and notices in redistributed artifacts.

- Django, asgiref and idna use BSD-3-Clause. fhir.resources and sqlparse report BSD licenses.
- Gunicorn, WhiteNoise, django-axes and Pydantic use MIT.
- dnspython uses ISC, email-validator uses the Unlicense and typing-extensions uses PSF-2.0.
- Psycopg and psycopg-binary use LGPL-3.0-only. Keep them replaceable and review library source, notice and relinking obligations when shipping containers.

Permissive dependencies appear compatible with the proposed Apache license subject to notice requirements. Review bundled native libraries, base images, development tools, HL7 terminology and applicable trademarks separately before redistribution. This inventory is preliminary.
