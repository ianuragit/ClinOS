# Deployment and trust boundaries

```mermaid
flowchart LR
    subgraph Host
    Browser -->|Loopback HTTP 8000| Web
    subgraph Docker
    Web[Gunicorn and Django] -->|Private network| DB[(PostgreSQL 16)]
    DB --> Volume
    end
    Operator -->|Trusted CLI| Web
    end
```

The host, Docker operator and database administrator are trusted. The database has no host port. The volume survives container recreation. Use the [runbook](../deployment/README.md). There is no public ingress, external identity provider, telemetry, worker or scheduled backup.
