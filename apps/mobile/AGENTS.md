<!-- Heloyu: the root AGENTS.md applies here and takes precedence. -->

> **Heloyu rules first.** The repository's root [`AGENTS.md`](../../AGENTS.md) (testing, acceptance criteria, Design V3, EN/AR, quality gates) applies to all work in this app and takes precedence over anything below. See also [docs/testing.md](../../docs/testing.md).

This is an Expo/React Native mobile application. Prioritize mobile-first patterns, performance, and cross-platform compatibility.

## Expo has changed — do not trust your training data

Expo ships breaking changes every SDK release. APIs you remember are likely renamed, moved, or removed. Before writing any code that touches an Expo, EAS, or React Native API:

1. Read the major version of the `expo` package in `package.json`.
2. Fetch the matching versioned docs: `https://docs.expo.dev/versions/v<major>.0.0/`
3. For anything else, fetch https://docs.expo.dev/llms.txt — an index of all Expo docs with corrections to common LLM misconceptions. Follow its links to the specific page you need; never answer from memory.

## Commands

Use `bunx` instead of `npx` if the project uses bun (`bun.lock` present).

```bash
npx expo install <package>  # ALWAYS use instead of npm/yarn/pnpm/bun add — resolves SDK-compatible versions
npx expo start              # start the dev server
npx expo lint               # lint
npx tsc --noEmit            # typecheck
npx expo-doctor             # diagnose dependency and config issues
npx expo install --fix      # fix incompatible package versions
```

Run lint and typecheck before declaring any task done.

## Navigation & Routing

- Use **Expo Router** for all navigation. Routes live in `src/app/` — every file there is a screen, `_layout.tsx` files define navigators. Keep non-route code (components, hooks, utils) outside `src/app/`.
- Import `Link`, `router`, and `useLocalSearchParams` from `expo-router`.
- Docs: https://docs.expo.dev/router/introduction.md

## Building with EAS

Use EAS to build, sign, and submit the app in the cloud (`eas build`, `eas submit`) and to ship over-the-air updates (`eas update`) — no local Xcode or Android Studio required. Run EAS CLI as `bunx eas-cli <command>` in Bun projects, or `npx eas-cli@latest <command>` otherwise; substitute that for bare `eas` in docs examples.
Docs: https://docs.expo.dev/eas/index.md

## Rules

- If `ios/` and `android/` directories do not exist, they are generated (Continuous Native Generation). Never create or edit them by hand — configure native behavior in `app.json` and config plugins.
- Expo Go only includes its bundled native modules. After adding a library with native code, the app needs a development build: `npx expo run:ios|android` locally, or `eas build --profile development`.
- Prefer recommended Expo modules over third-party libraries, and check your available skills before adding dependencies. Docs: https://docs.expo.dev/versions/latest/index.md

## Testing in this app

- Component tests: Jest + React Native Testing Library next to the code in `__tests__/` (`make test-mobile`). Real network access is blocked in Jest; mock `@/lib/api`.
- Never put tests under `src/app/`: Expo Router makes them routes. Route tests live in `src/__tests__/routes/`.
- UI: build screens from `@/ui` (design-system components) and `@heloyu/design-tokens`; no hard-coded colours, sizes or fonts. Import icons from `@/ui/icons`, never from the `lucide-react-native` barrel (lint enforced). Dev-only screens go in `src/dev/` and `src/app/(dev)/`, which are excluded from production bundles.
- End to end: Maestro flows in `.maestro/` on the Android emulator against the isolated test API (`make test-mobile-e2e`). Use `testID`s for stable selectors.
  - While working, run only the affected flows: `make test-mobile-e2e FLOWS="design-system"`, or by tag (`TAGS=smoke`). `make test-changed` names them. Every flow runs at milestones (`make gate`).
  - A device preflight runs first and fails within seconds if adb hangs, no device is online or the dev build is missing. Don't use `adb root` or reset the emulator for tests.
  - Keep synchronisation condition-based: wait for an element or text (`extendedWaitUntil`, `scrollUntilVisible` to the next stable test ID, then `waitForAnimationToEnd`). Never add fixed sleeps, and never loosen an assertion to save time.
