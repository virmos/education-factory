import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));

// basePath is explicit so the same config works from the repo root during a
// host check and from /work inside bwrap, where process.cwd() differs.
export default [
  {
    ignores: ['node_modules/**', '.local/**', '.agent-factory/**', '**/*.min.js'],
  },
  {
    files: ['app.js', 'web/**/*.js', 'web/**/*.mjs', 'tests/node/**/*.cjs'],
    languageOptions: {
      ecmaVersion: 2023,
      sourceType: 'module',
    },
    basePath: process.env.KHTN_ESLINT_BASE_PATH || here,
    linterOptions: { reportUnusedDisableDirectives: 'error' },
    rules: {
      eqeqeq: ['error', 'always', { null: 'ignore' }],
      'no-eval': 'error',
      'no-implied-eval': 'error',
      'no-new-func': 'error',
      'no-script-url': 'error',
      'no-console': ['error', { allow: ['warn', 'error'] }],
      'no-undef': 'off',
    },
  },
  {
    files: ['web/pre_card_logic.js'],
    languageOptions: { sourceType: 'script', globals: { module: 'writable', define: 'readonly' } },
  },
  {
    files: ['app.js'],
    languageOptions: { sourceType: 'script' },
  },
  {
    files: ['tests/node/**/*.cjs', 'web/**/*.test.mjs'],
    rules: { 'no-console': 'off', 'no-script-url': 'off' },
  },
];
