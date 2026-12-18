# Technology and versions

Installed versions as of 2026-12-18, read from the lockfiles (`pnpm-lock.yaml`, `services/api/uv.lock`) and the toolchain. Upgrade Expo-managed packages with `npx expo install --fix`, never by hand.

## Toolchain

| Tool                      | Version                                        | Notes                               |
| ------------------------- | ---------------------------------------------- | ----------------------------------- |
| Node.js                   | 24.24.0 (nvm, `.nvmrc`)                        | Expo SDK 58 needs ≥ 22.13           |
| pnpm                      | 10.34.10 (`packageManager`)                    | isolated installs (default)         |
| Python                    | 3.12 (`.python-version`)                       | managed by uv 0.12.5                |
| JDK (Android builds)      | OpenJDK 17.0.21                                | React Native's recommended JDK      |
| Gradle / AGP / Kotlin     | 9.4.1 / 9.2.1 / 2.2.0                          | from the React Native 0.88 template |
| Android SDK               | compileSdk 37, targetSdk 36, minSdk 24         | Expo SDK 58 table                   |
| Android build-tools / NDK | 37.0.0 (+36.0.0 for a library) / 27.1.12297006 | CMake 3.22.1 installed by Gradle    |
| Docker Compose            | v5.3.0 via Docker Desktop                      |                                     |

## Mobile (`apps/mobile`)

| Package                                          | Version                    |
| ------------------------------------------------ | -------------------------- |
| expo / expo-router / expo-dev-client             | 58.1.4 / 58.1.1 / 58.0.23  |
| react-native / react                             | 0.88.2 / 19.3.0            |
| typescript                                       | 6.0.3                      |
| @tanstack/react-query                            | 5.108.9                    |
| zustand                                          | 5.1.0                      |
| react-hook-form / @hookform/resolvers / zod      | 7.93.0 / 7.0.22 / 4.6.7    |
| react-native-reanimated / react-native-worklets  | 4.7.1 / 0.13.3             |
| react-native-gesture-handler                     | 3.3.0                      |
| react-native-svg / lucide-react-native           | 15.16.0 / 1.94.0           |
| i18next / react-i18next / expo-localization      | 27.2.15 / 18.0.3 / 58.0.5  |
| expo-secure-store / expo-sqlite / expo-image     | 58.0.4 / 58.0.19 / 58.0.19 |
| jest / jest-expo / @testing-library/react-native | 30.5.2 / 58.0.17 / 14.1.1  |
| eslint / eslint-config-expo                      | 10.17.0 / 58.0.4           |

## Admin (`apps/admin`)

| Package                   | Version         |
| ------------------------- | --------------- |
| next / eslint-config-next | 16.5.3 / 16.5.3 |
| react / react-dom         | 19.3.0 / 19.3.0 |
| typescript / eslint       | 6.0.3 / 10.17.0 |
| i18next / zod             | 27.2.15 / 4.6.7 |

## Repository tooling

prettier 3.10.3, typescript-eslint 8.76.0. Shared packages are tested with Node's built-in test runner and its built-in coverage (no extra dependency).

## Testing tools outside the lockfiles

| Tool        | Version | Notes                                                                                 |
| ----------- | ------- | ------------------------------------------------------------------------------------- |
| Maestro CLI | 2.14.0  | `~/.maestro/bin/maestro`, from the official GitHub release; see [testing](testing.md) |

See [testing.md](testing.md) for how they fit together.

## Backend (`services/api`)

| Package                        | Version                   |
| ------------------------------ | ------------------------- |
| fastapi / starlette / uvicorn  | 0.168.3 / 1.11.0 / 0.58.0 |
| pydantic / pydantic-settings   | 2.14.4 / 2.16.4           |
| sqlalchemy / asyncpg / alembic | 2.1.10 / 0.32.0 / 1.20.1  |
| redis (client)                 | 8.2.1                     |
| celery / kombu                 | 5.7.0 / 5.7.0             |
| httpx                          | 0.29.0                    |
| pytest / pytest-asyncio        | 9.2.0 / 1.5.0             |
| pytest-cov / coverage          | 7.1.0 / 7.18.0            |
| ruff / mypy                    | 0.17.8 / 2.5.0            |

## Local services (`compose.yaml`)

| Service        | Image                                      |
| -------------- | ------------------------------------------ |
| PostgreSQL     | `postgres:17.12-alpine`                    |
| Redis          | `redis:7.4.12-alpine`                      |
| Object storage | `chrislusf/seaweedfs:4.58` (S3 API)        |
| Email testing  | `axllent/mailpit:v1.35.1`                  |
| API base image | `python:3.12.16-slim-bookworm` + uv 0.12.5 |

## Deferred to their implementation phases

OpenAI, LiveKit/WebRTC, authentication providers, account verification, RevenueCat, AdMob, push notifications and the S3 client library in the backend.
