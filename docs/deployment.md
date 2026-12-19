# CrashLink backend deployment

This guide deploys the FastAPI backend to Render and connects it to a Supabase
PostgreSQL database through Supabase's **Session pooler** URI.

## 1. Prepare the Supabase connection

1. Create or select the CrashLink project in Supabase.
2. Open **Connect** (or **Database > Connect**) and select **Session pooler**.
3. Copy the PostgreSQL URI. It should use the Session pooler host and port `5432`,
   similar to:

   ```text
   postgresql://postgres.<project-ref>:<password>@aws-<index>-<region>.pooler.supabase.com:5432/postgres
   ```

4. URL-encode any special characters in the database password before placing the
   URI in an environment variable. Do not commit the URI or password to Git.

## 2. Create the Render service

1. Push the repository to GitHub and create a new **Blueprint** in Render, or
   create a new Web Service from the repository.
2. If Render does not use `render.yaml` automatically, configure the service with:

   - **Root Directory:** `backend`
   - **Runtime:** Python
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/api/health`

   The checked-in [`render.yaml`](../render.yaml) contains the same settings and
   declares the secret environment variables as unsynced values.

## 3. Add the Render environment variables

In the Render service, open **Environment** and add each value below. Use the
checklist before the first deploy and again when cloning the service into a new
environment.

- [ ] `DATABASE_URL` — the Supabase **Session pooler** PostgreSQL URI from step 1.
- [ ] `GEMINI_API_KEY` — the Gemini API key used by the backend.
- [ ] `TWILIO_ACCOUNT_SID` — the Twilio account SID.
- [ ] `TWILIO_AUTH_TOKEN` — the Twilio auth token; keep it secret.
- [ ] `TWILIO_PHONE_NUMBER` — the Twilio sender number in E.164 format, for example
      `+15551234567`.
- [ ] `ORS_API_KEY` — the OpenRouteService API key.
- [ ] `CORS_ORIGINS` — comma-separated browser origins, for example
      `https://dashboard.example.com,https://staging-dashboard.example.com`.
      Do not include a trailing slash in an origin.

For a non-demo deployment, also set `DEMO_MODE=false` and set
`APP_ENV=production` if those settings are available in the service. Never put
secrets in `render.yaml`, source code, or committed `.env` files.

## 4. Apply database migrations

After the first deploy, open the Render service's **Shell** and run this from the
backend root:

```bash
alembic upgrade head
```

Run the same command after deploying a change that adds a new migration. Confirm
that the command completes successfully before smoke-testing API routes that
depend on the database.

## 5. Smoke-test the deployed service

Replace `<render-service-url>` with the service URL shown by Render.

```bash
curl -i https://<render-service-url>.onrender.com/api/health
curl -i https://<render-service-url>.onrender.com/docs
```

The health request should return HTTP `200` and JSON. The docs request should
return HTTP `200` and the FastAPI Swagger UI HTML. A successful health response
only confirms that the web process is serving; it does not prove that a database
query or migration succeeded.

## Known limitations

- This checkout does not currently contain `alembic.ini` or an Alembic migration
  directory. `alembic upgrade head` therefore cannot run until the database
  branch adds those files.
- The current settings model uses `TWILIO_FROM_NUMBER`, not
  `TWILIO_PHONE_NUMBER`. Until the application maps the requested variable, set
  `TWILIO_FROM_NUMBER` to the same E.164 sender value in Render as a compatibility
  variable.
- The current `CORSMiddleware` configuration allows `*` and does not read
  `CORS_ORIGINS`. The variable is documented and declared for deployment, but it
  will have no effect until the application parses it and passes the resulting
  origins to `CORSMiddleware`.
- `/api/health` does not query PostgreSQL, so it is not a database connectivity
  check.
