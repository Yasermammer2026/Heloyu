# Environment variables

Local values live in `.env` at the repository root, created from `.env.example` by `make setup`. `.env` is git-ignored. The example contains throwaway development values only; real secrets never go in the repository.

## Docker Compose and backend

| Variable                                              | Default (`.env.example`)           | Used by           | Purpose                                          |
| ----------------------------------------------------- | ---------------------------------- | ----------------- | ------------------------------------------------ |
| `API_PORT`                                            | `8000`                             | compose           | Host port for the API (127.0.0.1 only)           |
| `POSTGRES_PORT`                                       | `5432`                             | compose           | Host port for PostgreSQL                         |
| `REDIS_PORT`                                          | `6379`                             | compose           | Host port for Redis                              |
| `S3_PORT`                                             | `8333`                             | compose           | Host port for the S3 API                         |
| `MAILPIT_UI_PORT`                                     | `8025`                             | compose           | Mailpit web UI and API                           |
| `MAILPIT_SMTP_PORT`                                   | `1025`                             | compose           | Mailpit SMTP                                     |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `heloyu` / dev password / `heloyu` | postgres, backend | Database credentials                             |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY`                     | dev values                         | s3                | The only S3 identity; anonymous access is denied |
| `S3_BUCKET`                                           | `heloyu-local`                     | (future) backend  | Bucket name for uploads                          |
| `LOG_LEVEL`                                           | `INFO`                             | backend           | Python log level                                 |
| `CORS_ORIGINS`                                        | admin + Metro origins              | api               | Comma-separated allowed browser origins          |

The backend (`heloyu.core.config.Settings`) reads these, with compose providing them inside containers:

| Variable                | Default outside Docker                                     |
| ----------------------- | ---------------------------------------------------------- |
| `ENVIRONMENT`           | `development`                                              |
| `DATABASE_URL`          | `postgresql+asyncpg://heloyu:heloyu@localhost:5432/heloyu` |
| `REDIS_URL`             | `redis://localhost:6379/0`                                 |
| `CELERY_BROKER_URL`     | `redis://localhost:6379/1`                                 |
| `CELERY_RESULT_BACKEND` | `redis://localhost:6379/2`                                 |

## Mobile (`apps/mobile`)

| Variable              | Default                 | Notes                                                                                                                                                               |
| --------------------- | ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `EXPO_PUBLIC_API_URL` | `http://localhost:8000` | Inlined into the JS bundle at build time, so **never put secrets in `EXPO_PUBLIC_*`**. The Android emulator reaches it through `adb reverse tcp:<port> tcp:<port>`. |

Expo reads `.env` files from the app folder, so for the mobile app export the variable or place it in `apps/mobile/.env.local` (git-ignored).

## Admin (`apps/admin`)

| Variable  | Default                 | Notes                                                                |
| --------- | ----------------------- | -------------------------------------------------------------------- |
| `API_URL` | `http://localhost:8000` | Server-side only (`server-only` module); not exposed to the browser. |

## Testing

The isolated test stack (`compose.test.yaml`) has its own fixed, test-only credentials and never reads the development values above. Its ports can be set in `.env`: `TEST_POSTGRES_PORT` (25432), `TEST_REDIS_PORT` (26379), `TEST_API_PORT` (18000), `TEST_METRO_PORT` (8082), `TEST_ADMIN_PORT` (3101), `TEST_ADMIN_DOWN_PORT` (3102). Test runs set `ENVIRONMENT=test` and the test URLs themselves. See [testing.md](testing.md).

## Port clashes

If another local project already uses a port, change it in `.env` only. For example, on the original development machine `API_PORT=8001`, so `EXPO_PUBLIC_API_URL` and `API_URL` point at `http://localhost:8001`.
