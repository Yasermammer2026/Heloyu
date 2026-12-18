const { defineConfig, globalIgnores } = require('eslint/config');
const expoConfig = require('eslint-config-expo/flat');

module.exports = defineConfig([
  globalIgnores(['dist/*', '.expo/*', 'android/*', 'ios/*']),
  expoConfig,
  // eslint-plugin-react 7.x can't auto-detect the React version under ESLint 10; keep in step with package.json.
  { settings: { react: { version: '19.3' } } },
]);
