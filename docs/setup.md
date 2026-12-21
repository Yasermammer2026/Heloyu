# Development setup

## Machine (done in Phase 1)

Windows 11 + WSL2 Ubuntu 24.04 with mirrored networking (`C:\Users\<you>\.wslconfig`: `networkingMode=mirrored`).

| Where   | Tool                                                                                                                                                                                                                                                           |
| ------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| WSL     | Git (credentials via Git Credential Manager from Git for Windows), nvm + Node 24 LTS, pnpm 10, Python 3.12, uv, Docker CLI (Docker Desktop integration), OpenJDK 17, Android SDK (cmdline-tools, platform 37, build-tools 37.0.0, NDK 27.1) in `~/Android/Sdk` |
| Windows | Docker Desktop (WSL integration for Ubuntu), VS Code + WSL extension, Android Studio, Android SDK + emulator, AVD `heloyu_pixel`                                                                                                                               |

`~/.bashrc` sets `ANDROID_HOME=$HOME/Android/Sdk`, `JAVA_HOME`, PATH entries, and `ADB_SERVER_SOCKET=tcp:localhost:5037`. The last one makes WSL's `adb` use the Windows ADB server that owns the emulator.

Work in the Linux filesystem (`~/projects/heloyu`), not under `/mnt/c`: file watching and installs are much faster there.

## First run

```bash
cd ~/projects/heloyu
make setup      # .env from .env.example, pnpm install, uv sync
make up         # Postgres, Redis, Auth, API, worker, beat, S3, Mailpit (waits until healthy); rerun after
                # changing Python dependencies: it rebuilds the API image, which source reloads don't
make migrate    # Alembic: apply new revisions to the dev database
curl localhost:8000/health/ready   # use your API_PORT if you changed it
```

## Mobile (Android development build)

1. Start the emulator on Windows: `emulator -avd heloyu_pixel` (or Android Studio → Device Manager).
2. In WSL, check that it's visible: `adb devices` should list `emulator-5554`.
3. First time, or after adding a native dependency:
   ```bash
   make android   # adb reverse for Metro + API, then expo run:android (first build ≈15 min)
   ```
4. Every other time:
   ```bash
   make mobile    # adb reverse + Metro; then open Heloyu on the emulator
   ```

Both targets read `API_PORT` from `.env`. They set `EXPO_PUBLIC_API_URL=http://localhost:<API_PORT>` and `REACT_NATIVE_PACKAGER_HOSTNAME=localhost`, so the app reaches Metro and the API through `adb reverse` tunnels rather than the PC's LAN address.

Fast Refresh: save a file (including in `packages/*`) and the app updates in place.

On first launch the development client asks for "nearby devices" permission. It's only used to discover dev servers on the network and doesn't exist in release builds.

### Troubleshooting

- **`adb` commands hang:** the Windows ADB server is stuck. In PowerShell run `adb kill-server; adb start-server`.
- **`device 'emulator-5554' not found`:** the emulator closed (it can run out of memory during the first Gradle build). Start it again and rerun `make android`; the build is cached.
- **Blank screen or "could not connect":** run `make mobile` again (it re-creates the `adb reverse` tunnels), then reload the app.

## Admin

```bash
pnpm --filter @heloyu/admin dev            # http://localhost:3001 → redirects to /en or /ar
```

Set `API_URL` if the API isn't on `http://localhost:8000`.

## Everyday commands

```bash
make help        # list all targets
make check       # lint, format, types, all unit + integration tests with coverage gates, admin build
make test        # unit + integration regression suite (isolated test stack, no device)
make test-e2e    # Playwright admin + Maestro on the emulator
make logs s=worker
make down        # stop the stack (volumes kept); `docker compose down -v` also deletes data
```

## Local service URLs

| Service            | URL                                             |
| ------------------ | ----------------------------------------------- |
| API docs (OpenAPI) | http://localhost:8000/docs                      |
| Mailpit            | http://localhost:8025                           |
| S3 endpoint        | http://localhost:8333 (credentials from `.env`) |
| PostgreSQL         | `localhost:5432`                                |
| Redis              | `localhost:6379`                                |

## Testing

See [testing.md](testing.md) for the test architecture, commands, isolated test environment and troubleshooting.
