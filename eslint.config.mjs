// Lint config for the shared packages. Apps have their own configs (Expo, Next.js).
import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['apps/**', 'services/**', '**/node_modules/**'] },
  ...tseslint.configs.strict,
);
