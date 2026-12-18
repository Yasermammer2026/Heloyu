# Features

Each product feature gets its own folder here, created when the feature is built:

```
features/<name>/
  components/   UI owned by the feature
  hooks/        TanStack Query hooks and feature logic
  api.ts        calls through @heloyu/api-client
  store.ts      Zustand store, only if the feature needs client state
  index.ts      the feature's public surface; other code imports only from here
```

Routes in `src/app/` stay thin and import from features. Features don't import from each other's internals.
