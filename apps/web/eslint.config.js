// ESLint flat configuration enforcing TypeScript, React Hooks, and unsafe-HTML guards.

import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import tseslint from 'typescript-eslint'
import { defineConfig, globalIgnores } from 'eslint/config'

export default defineConfig([
  globalIgnores(['dist', 'coverage', 'playwright-report', 'test-results']),
  {
    files: ['playwright.config.ts', 'e2e/**/*.ts'],
    languageOptions: {
      globals: globals.node,
    },
  },
  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      js.configs.recommended,
      tseslint.configs.recommended,
      reactHooks.configs.flat.recommended,
      reactRefresh.configs.vite,
    ],
    languageOptions: {
      ecmaVersion: 2022,
      globals: globals.browser,
    },
    rules: {
      'no-eval': 'error',
      'no-implied-eval': 'error',
      'no-script-url': 'error',
      // Disallow unsafe DOM HTML injection APIs across React and TypeScript code.
      'no-restricted-properties': [
        'error',
        {
          property: 'innerHTML',
          message: 'Direct innerHTML assignment risks XSS; render React JSX text instead.',
        },
        {
          property: 'outerHTML',
          message: 'Direct outerHTML assignment risks XSS; render React JSX text instead.',
        },
        {
          property: 'insertAdjacentHTML',
          message: 'insertAdjacentHTML risks XSS; render React JSX text instead.',
        },
        {
          object: 'document',
          property: 'write',
          message: 'document.write is disallowed.',
        },
      ],
      'no-restricted-syntax': [
        'error',
        {
          selector: 'JSXAttribute[name.name="dangerouslySetInnerHTML"]',
          message: 'dangerouslySetInnerHTML is forbidden to prevent XSS.',
        },
      ],
    },
  },
])
