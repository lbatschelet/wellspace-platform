import js from '@eslint/js'
import jsxA11y from 'eslint-plugin-jsx-a11y'
import hooks from 'eslint-plugin-react-hooks'
import { defineConfig } from 'eslint/config'
import tseslint from 'typescript-eslint'

const forbid = (...group) => ({
  'no-restricted-imports': [
    'error',
    { patterns: [{ group, message: 'See "Structure" in CONTRIBUTING.md.' }] },
  ],
})

const QUESTION_TYPE = 'Literal[value=/^(slider|steps|choice|influence|text)$/]'
const COMPARED = `BinaryExpression:has(> MemberExpression[property.name='type']) > ${QUESTION_TYPE}`
const SWITCHED = `SwitchStatement[discriminant.property.name='type'] > SwitchCase > ${QUESTION_TYPE}`

export default defineConfig(
  { ignores: ['**/dist', '**/coverage', 'packages/api/src/schema.ts', '**/*.js', '**/*.mjs'] },
  js.configs.recommended,
  tseslint.configs.strictTypeChecked,
  tseslint.configs.stylisticTypeChecked,
  jsxA11y.flatConfigs.strict,
  hooks.configs.flat.recommended,
  {
    languageOptions: { parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname } },
    rules: {
      complexity: ['error', 8],
      'max-lines-per-function': ['error', { max: 90, skipBlankLines: true, skipComments: true }],
      'max-lines': ['error', { max: 300, skipBlankLines: true, skipComments: true }],
      'no-console': 'error',
      eqeqeq: 'error',
      '@typescript-eslint/restrict-template-expressions': ['error', { allowNumber: true }],
    },
  },
  { files: ['packages/**'], rules: forbid('@wellspace/survey*', '@wellspace/studio*', '**/apps/**') },
  { files: ['packages/{design,viewer,api}/**'], rules: forbid('@wellspace/*', '**/apps/**') },
  { files: ['apps/survey/**'], rules: forbid('@wellspace/studio*', '**/studio/**', '@wellspace/*/src/*') },
  { files: ['apps/studio/**'], rules: forbid('@wellspace/survey*', '**/survey/**', '@wellspace/*/src/*') },
  {
    files: ['apps/**'],
    ignores: ['**/*.test.{ts,tsx}'],
    rules: {
      'no-restricted-syntax': [
        'error',
        {
          selector: `${COMPARED}, ${SWITCHED}`,
          message: 'Ask @wellspace/questions what a type can do. A new type changes no app.',
        },
      ],
    },
  },
  { files: ['**/*.test.{ts,tsx}', 'tests/**'], rules: { 'max-lines-per-function': 'off' } },
)
