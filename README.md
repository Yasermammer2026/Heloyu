# Heloyu

A small world of real people, met through language, one conversation at a time.

Heloyu is a cross-platform language exchange app: partners and small circles practise together, with optional AI help. This repository holds the mobile app, the admin dashboard, the backend and local infrastructure.

**Status: Phase 2, project foundation.** The toolchain is in place end to end; no product features yet.

## Quick start

```bash
make setup   # dependencies + .env
make up      # local stack in Docker
make check   # lint, types, tests with coverage gates, build
```

Full instructions: [docs/setup.md](docs/setup.md).

## Layout

| Path              | What                                                             |
| ----------------- | ---------------------------------------------------------------- |
| `apps/mobile`     | Expo / React Native app (TypeScript, Expo Router, dev builds)    |
| `apps/admin`      | Next.js admin dashboard                                          |
| `packages/*`      | Shared TypeScript: `api-client`, `design-tokens`, `localization` |
| `services/api`    | FastAPI API + Celery worker (one Python codebase)                |
| `infrastructure/` | Backend Dockerfile                                               |
| `docs/`           | Documentation                                                    |
| `Doc/`            | Design files. **Heloyu — Design V3** is the official design      |

## Documentation

- [Setup](docs/setup.md)
- [Testing](docs/testing.md) and the mandatory [development rules](AGENTS.md)
- [Architecture](docs/architecture.md)
- [Technology and versions](docs/tech-stack.md)
- [Environment variables](docs/environment.md)
- [Design direction](docs/design.md)
- [Decisions](docs/decisions.md)
