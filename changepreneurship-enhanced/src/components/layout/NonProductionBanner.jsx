import { TestTube2 } from 'lucide-react'

import { useI18n } from '../../contexts/I18nContext.jsx'
import { NON_PRODUCTION_MODE, resolveNonProductionMode } from '../../lib/nonProductionMode.js'

const MODE_LABEL_KEYS = Object.freeze({
  [NON_PRODUCTION_MODE.DEVELOPMENT]: 'environment.nonProduction.mode.development',
  [NON_PRODUCTION_MODE.DEMO]: 'environment.nonProduction.mode.demo',
  [NON_PRODUCTION_MODE.E2E]: 'environment.nonProduction.mode.e2e',
  [NON_PRODUCTION_MODE.TEST]: 'environment.nonProduction.mode.test',
  [NON_PRODUCTION_MODE.TEST_HELPER]: 'environment.nonProduction.mode.testHelper',
})

export default function NonProductionBanner({ withSidebarOffset = false }) {
  const { t } = useI18n()
  const mode = resolveNonProductionMode(import.meta.env)

  if (!mode) return null

  return (
    <aside
      role="status"
      aria-label={t('environment.nonProduction.title')}
      data-environment-mode={mode}
      className={`sticky top-0 z-30 w-full border-b border-amber-400/35 bg-amber-950/95 py-2 text-amber-100 shadow-sm backdrop-blur md:px-6 ${
        withSidebarOffset ? 'pl-14 pr-4' : 'px-4'
      }`}
    >
      <div className="mx-auto flex max-w-7xl items-start gap-2.5">
        <TestTube2 aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
        <p className="min-w-0 text-xs leading-5 sm:text-sm">
          <span className="font-semibold">
            {t(MODE_LABEL_KEYS[mode])}: {t('environment.nonProduction.title')}
          </span>{' '}
          <span className="text-amber-100/85">
            {t('environment.nonProduction.description')}
          </span>
        </p>
      </div>
    </aside>
  )
}
