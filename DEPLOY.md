# Backend deploy guide

Local config lives in `.env` (copy from [`.env.example`](.env.example)).
Production config lives in GitHub environment secrets. CI/CD uses OIDC,
so no AWS keys are stored anywhere.

## One-time AWS setup

1. Log in: `aws sts get-caller-identity` must succeed (`ap-south-1`).
2. Run `./infra/bootstrap.sh`. It creates the OIDC provider, deploy role,
   ECR repo, and ECS roles, then prints the secret values.
3. Create Postgres with pgvector. Easiest is Neon or Supabase (one click,
   enable `pgvector`); RDS PostgreSQL 16 also works. Then:
   - `CREATE EXTENSION vector;`
   - `DATABASE_URL='<url>' python scripts/init_db.py`
4. In GitHub repo Settings → Environments → `dev`, add secrets from the
   script output: `AWS_DEPLOY_ROLE_ARN`, `ECS_EXECUTION_ROLE_ARN`,
   `ECS_INFRASTRUCTURE_ROLE_ARN`, `DATABASE_URL`, `GROQ_API_KEY`,
   `JWT_SECRET_KEY` (`openssl rand -hex 32`), `ADMIN_USERNAME`,
   `ADMIN_PASSWORD`. Add variable `CORS_ORIGINS` with the CloudFront URL
   once the frontend exists (until then any push deploys with localhost CORS,
   so set it right after the frontend bootstrap).

## Deploy

Push to `main`. The `test` job runs `pytest` first; the deploy job builds
the Docker image, pushes to ECR, and updates the ECS Express service.
Pull requests run tests only.

Verify: `curl https://<ecs-service-url>/health` → `{"status":"ok",...}`.

## Notes

- `APP_ENV=production` is set by the workflow; the app refuses to boot in
  production without `JWT_SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`.
- `OPENAI_API_KEY` is not used by the code; only `GROQ_API_KEY` is needed.
- Local dev: `docker compose up -d postgres`, then
  `uvicorn app.main:app --reload`.

