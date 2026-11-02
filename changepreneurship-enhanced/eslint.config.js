import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'

export default [
  { ignores: ['dist', 'outputs/**', 'src/components/_deprecated/**', '**/*.backup.jsx'] },
  {
    files: ['**/*.{js,jsx}'],
    languageOptions: {
      ecmaVersion: 2020,
      globals: {
        ...globals.browser,
        ...globals.node,
      },
      parserOptions: {
        ecmaVersion: 'latest',
        ecmaFeatures: { jsx: true },
        sourceType: 'module',
      },
    },
    plugins: {
      'react-hooks': reactHooks,
      'react-refresh': reactRefresh,
    },
    rules: {
      ...js.configs.recommended.rules,
      'react-hooks/rules-of-hooks': 'error',
      'react-hooks/exhaustive-deps': 'warn',
      'no-unused-vars': ['warn', {
        // JSX component variables conventionally use PascalCase. Core ESLint
        // does not count a JSX tag as a variable read without eslint-plugin-react.
        argsIgnorePattern: '^[A-Z_]',
        varsIgnorePattern: '^[A-Z_]',
        caughtErrorsIgnorePattern: '^_',
      }],
      'no-empty': ['warn', { allowEmptyCatch: true }],
      'no-case-declarations': 'warn',
      'react-refresh/only-export-components': [
        'warn',
        { allowConstantExport: true },
      ],
    },
  },
  {
    files: ['src/components/ui/{badge,button,form,navigation-menu,sidebar,toggle}.jsx'],
    rules: {
      'react-refresh/only-export-components': ['warn', {
        allowConstantExport: true,
        allowExportNames: [
          'badgeVariants',
          'buttonVariants',
          'navigationMenuTriggerStyle',
          'toggleVariants',
          'useFormField',
          'useSidebar',
        ],
      }],
    },
  },
  {
    files: ['src/contexts/{Assessment,Auth,I18n,Navigation,VentureState}Context.jsx'],
    rules: {
      'react-refresh/only-export-components': ['warn', {
        allowConstantExport: true,
        allowExportNames: [
          'ENTREPRENEUR_ARCHETYPES',
          'useAssessment',
          'useAuth',
          'useI18n',
          'useNavigation',
          'useVentureState',
        ],
      }],
    },
  },
  {
    files: ['src/pages/OnboardingPage.jsx'],
    rules: {
      'react-refresh/only-export-components': ['warn', {
        allowConstantExport: true,
        allowExportNames: ['isOnboardingDone', 'markOnboardingDone'],
      }],
    },
  },
]
