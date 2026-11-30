# Full Stack FastAPI Template

[![Test Docker Compose](../../actions/workflows/test-docker-compose.yml/badge.svg)](../../actions/workflows/test-docker-compose.yml)
[![Test Backend](../../actions/workflows/test-backend.yml/badge.svg)](../../actions/workflows/test-backend.yml)

## Trying the roles

Start the stack as usual (`docker compose watch`). With `FASTAPI_ENV=development` (the default `.env`) these logins exist, password `changethis`:
- `admin@example.com`: everything, including Admin (add / edit / delete users, change roles and active status) and Metrics.
- `manager@example.com`: Admin page read-only (no add / edit / delete) and Metrics; only their own items.
- `member@example.com`: own profile, password, items and account deletion; opening `/admin` or `/metrics` redirects to `/`.

## Notes

- Migration `2b7e4c1d9a3f` replaces `is_superuser` with `role` and drops the old column in the same release, so stop old backend instances before running it. A real rolling deploy would split it: add `role` now, drop `is_superuser` in a later release.
- To re-check the migration against a populated database: `cd backend && uv run python scripts/check_role_migration.py` (needs the `db` container).
- Pre-existing template bug, not fixed here: `POST /api/v1/password-recovery-html-content/{email}` sends an invalid `subject:` response header, which strict HTTP clients (e.g. httpx) reject.
- The last-active-admin guard locks the admin rows (`SELECT ... FOR UPDATE`), but it isn't tested under real concurrency.
- The backend tests delete all users from the dev database when they finish (template behavior), so run `cd backend && uv run bash scripts/prestart.sh` or restart the stack to get the demo users back.
- Time spent: about an hour (≈70 minutes by file and commit timestamps, including reading the task and preparing).
- AI conversation: the complete raw export of the Claude Code session used for this task is in [`ai-conversations/`](ai-conversations/). It is unedited; it contains no secrets, so nothing was redacted.

## Technology Stack and Features

- ⚡ [**FastAPI**](https://fastapi.tiangolo.com) for the Python backend API.
  - 🧰 [SQLModel](https://sqlmodel.tiangolo.com) for the Python SQL database interactions (ORM).
  - 🔍 [Pydantic](https://docs.pydantic.dev), used by FastAPI, for the data validation and settings management.
  - 💾 [PostgreSQL](https://www.postgresql.org) as the SQL database.
- 🚀 [React](https://react.dev) for the frontend.
  - 🧩 Built into the backend application and served by FastAPI on the same domain as the API.
  - 💃 Using TypeScript, hooks, [Vite](https://vitejs.dev), and other parts of a modern frontend stack.
  - 🎨 [Tailwind CSS](https://tailwindcss.com) and [shadcn/ui](https://ui.shadcn.com) for the frontend components.
  - 🤖 An automatically generated frontend client.
  - 🧪 [Playwright](https://playwright.dev) for end-to-end testing.
  - 🦇 Dark mode support.
- ☁️ [FastAPI Cloud](https://fastapicloud.com) for deployment.
- 🐋 [Docker Compose](https://www.docker.com) for local services and self-hosted deployment.
  - 📞 [Traefik](https://traefik.io) as a reverse proxy with automatic HTTPS.
- 🔒 Secure password hashing by default.
- 🔑 JWT (JSON Web Token) authentication.
- 📫 Email-based password recovery.
- ✉️ [React Email](https://react.email) for email templates.
- 📬 [Mailpit](https://mailpit.axllent.org) for local email testing during development.
- ✅ Tests with [Pytest](https://pytest.org).
- 🏭 CI (continuous integration) and CD (continuous deployment) based on GitHub Actions.

### Dashboard Login

![Dashboard login screenshot](img/login.png)

### Dashboard - Admin

![Admin dashboard screenshot](img/dashboard.png)

### Dashboard - Items

![Items dashboard screenshot](img/dashboard-items.png)

### Dashboard - Dark Mode

![Dark mode dashboard screenshot](img/dashboard-dark.png)

### React Email Templates

![Email templates screenshot](img/react-email.png)

### Mailpit - Local Email Testing

![Mailpit screenshot](img/mailpit.png)

### Interactive API Documentation

![API docs](img/docs.png)

## How to Use It

Click the **Use this template** button at the top of this page to create a new repository.

## Backend Development

Backend docs: [backend/README.md](./backend/README.md).

## Frontend Development

Frontend docs: [frontend/README.md](./frontend/README.md).

## Deployment

FastAPI Cloud deployment: [deployment.md](./deployment.md).

Self-hosted deployment with Docker Compose: [deployment-docker-compose.md](./deployment-docker-compose.md).

## Development

General development docs: [development.md](./development.md).

This includes the local FastAPI and Vite workflow, Docker Compose services, `.env` configuration, and more.

## Release Notes

Check the file [release-notes.md](./release-notes.md).

## License

The Full Stack FastAPI Template is licensed under the terms of the MIT license.
