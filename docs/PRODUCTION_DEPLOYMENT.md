# Production deployment

## Supported architecture

The supported public deployment is a Render Blueprint containing one Flask/Waitress web service, one managed PostgreSQL database, one private Render Key Value instance for shared rate limiting, and one encrypted persistent disk mounted at `/var/data/medforensics`. Render terminates HTTPS and forwards exactly one trusted proxy hop. The attached disk intentionally fixes the web service at one instance; it stores private evidence, generated reports, investigation packages, and derived forensic artifacts. Browser downloads continue through authenticated, case-authorized Flask routes.

SQLite and local filesystem storage remain supported for development and tests. They are rejected by production configuration validation.

Meridian remains a separate local/research application and is not included in this public Blueprint. It may be deployed later as an independently protected service and database, clearly labelled synthetic. Its package-export/import boundary is unchanged.

## One-time deployment

1. Put this repository in a private GitHub repository. Do not commit `.env`, runtime databases, evidence, reports, tokens, or credentials.
2. In Render, choose **New > Blueprint**, connect the repository, and select `render.yaml`.
3. Review the paid resources before approving them. The persistent disk and durable managed PostgreSQL tier are intentional production requirements.
4. After the first healthy deploy, open a Render Shell and run `python -m flask --app wsgi:application create-admin`. The password is entered interactively and is not stored in Blueprint configuration.

The deploy runs Alembic migrations before starting `serve.py`. Waitress binds to Render's `PORT`. Render's runtime-provided `RENDER_EXTERNAL_HOSTNAME` becomes the default trusted host and HTTPS public origin; explicit `TRUSTED_HOSTS` and `PUBLIC_BASE_URL` values remain available for custom domains. `/health` returns only application name, version, and availability while checking the database and all durable storage roots.

## Operations and recovery

- Use Render's PostgreSQL point-in-time recovery and managed backups for database recovery. The built-in SQLite backup command is development-only and intentionally refuses PostgreSQL.
- Render encrypts persistent disks and creates disk snapshots. Evidence/report recovery must restore both PostgreSQL metadata and the matching disk snapshot.
- Worker credentials are created separately and may be revoked without changing browser accounts.
- Never expose port 5077 or the Flask development server publicly.
- Rotate `SECRET_KEY` only with a planned session invalidation. Rotate `WORKER_TOKEN_PEPPER` only after revoking and reissuing all worker tokens.

## Public acceptance checklist

After the public URL exists, run `python tools/public_acceptance.py --base-url https://HOST --username USERNAME`. The tool prompts for a password, verifies TLS, login/session/logout, safe product routes, `/health`, and the authenticated MFAI status surface. Complete a synthetic investigation in the UI and a worker round trip before declaring deployment complete.

Provider references: [Blueprint specification](https://render.com/docs/blueprint-spec), [Flask deployment](https://render.com/docs/deploy-flask), [health checks](https://render.com/docs/health-checks), and [persistent disks](https://render.com/docs/disks).
