const { defineConfig, globalIgnores } = require('eslint/config');
const expoConfig = require('eslint-config-expo/flat');

module.exports = defineConfig([
  globalIgnores(['dist/*', '.expo/*', 'android/*', 'ios/*']),
  expoConfig,
  // eslint-plugin-react 7.x can't auto-detect the React version under ESLint 10; keep in step with package.json.
  { settings: { react: { version: '19.3' } } },
  // The lucide barrel bundles every icon (Metro does not tree-shake): import icons from @/ui/icons.
  {
    files: ['src/**/*.{ts,tsx}'],
    ignores: ['src/ui/icons.ts'],
    rules: {
      '@typescript-eslint/no-restricted-imports': [
        'error',
        {
          paths: [
            {
              name: 'lucide-react-native',
              message: 'Import icons from @/ui/icons (one file per icon).',
              allowTypeImports: true,
            },
          ],
        },
      ],
    },
  },
]);
