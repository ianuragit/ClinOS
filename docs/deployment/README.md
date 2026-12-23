# Local deployment runbook

Follow the [quick start](../../README.md). Compose uses a private database network and persistent volume. Only the web port binds to host loopback. The image runs Gunicorn as UID 10001. Never expose this demo publicly.

If the Docker builder needs the host's trusted CA bundle on a managed Linux computer, use the following in the ClinOS directory instead of the ordinary build. The build secret is mounted only during installation. Keep certificate checks enabled.

```sh
docker build --secret id=ca,src=/etc/ssl/certs/ca-certificates.crt -t clinos-web .
```

Run `docker compose ps` and `docker compose logs --tail 30 web`. Check that the login form loads, then sign in and search for Mira Example. For missing tables run the migrate command again. For a port conflict stop the other local server. If PostgreSQL rejects authentication, restore the original private .env corresponding to that volume. Regenerating a password does not change the database user. Do not delete the volume to troubleshoot.

Before an upgrade, stop web writes, restrict permissions with `umask 077`, then run `docker compose exec -T db pg_dump -U clinos -Fc clinos > backup.dump` outside version control using a fresh protected destination. Encrypt backups separately. Rehearse pg_restore against a separate empty database and verify count, audit continuity and access boundaries. Restore has not been qualified. Rebuild, migrate, start and repeat the smoke check. Roll back code and data together from verified backups.

For migration 0003, follow the README upgrade steps after backup. Check row counts for patients, appointments, encounters, observations, notes and audit records before and after migration. Confirm existing free-text notes render, then use the synthetic history exercise. Consumers should handle entered-in-error status before operators enable correction workflows. Reversing this migration drops clinical history and correction metadata. Restore a consistent backup for rollback.
