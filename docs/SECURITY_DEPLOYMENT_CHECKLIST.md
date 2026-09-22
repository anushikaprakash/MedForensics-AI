# Deployment Security Checklist

## Before LAN demonstration

- Confirm `APP_ENV=lan`, a strong persistent `SECRET_KEY`, debug disabled, and synthetic data only.
- Confirm MedForensics and Meridian bind to separate ports and `/digital-twin` is absent from MedForensics.
- Restrict Windows Firewall rules to the Private profile and trusted subnet.
- Review active accounts and use least privilege; do not share administrator credentials.
- Keep upload, package, database, report, and backup directories restricted to the operating account.
- Verify a current database backup and evidence hashes before and after the demonstration.

## Before server deployment

- Use `APP_ENV=production`, Waitress, and an HTTPS reverse proxy.
- Set a unique 32+ character `SECRET_KEY`, approved absolute storage paths, `DATABASE_URL`, size limits, and `TRUSTED_HOSTS`.
- Enable `TRUST_PROXY_HEADERS` only when direct access is restricted and the trusted proxy overwrites forwarded headers.
- Set `HTTPS_ENABLED=true` and enable HSTS only after HTTPS is working for the final hostname.
- Use persistent/shared rate-limit storage if deploying multiple workers or instances.
- Disable unneeded AI, research, edge, and demonstration features.
- Centralize sanitized logs; never log passwords, cookies, authorization headers, API keys, raw evidence, or unrestricted form bodies.
- Test authentication, RBAC/IDOR denial, CSRF, upload validation, authorized downloads, backup restoration, and evidence integrity.
- Obtain organizational privacy, retention, incident-response, legal-hold, and real-healthcare-data approval.

SQLite is appropriate for localhost and a low-concurrency classroom LAN demonstration. It is not recommended for multi-instance, high-concurrency, or high-availability production. `DATABASE_URL` and `MERIDIAN_DATABASE_URL` permit a reviewed server database later without forcing a migration now.
