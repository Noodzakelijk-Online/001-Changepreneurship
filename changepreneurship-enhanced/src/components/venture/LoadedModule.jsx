import { Component } from 'react'
import { useI18n } from '../../contexts/I18nContext'
import { useModuleResource } from '../../lib/useModuleResource'

class ModuleRenderBoundary extends Component {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  componentDidCatch(error) { this.props.resource.reportError(error) }
  render() { return this.state.failed ? null : this.props.children }
}

function ModuleContent({ module, children }) { return children(module) }

export default function LoadedModule({ resource, children, label, testId = 'builder-module' }) {
  const { locale } = useI18n()
  const state = useModuleResource(resource)
  const dutch = locale === 'nl'
  if (resource && state.status === 'ready') return <ModuleRenderBoundary resource={resource}><ModuleContent module={state.module}>{children}</ModuleContent></ModuleRenderBoundary>
  const failed = !resource || state.status === 'error'
  return <section className="cp-builder-module space-y-3 py-4" data-testid={testId} aria-label={label} aria-busy={!failed}>
    <p role={failed ? 'alert' : 'status'}>{failed
      ? state.errorKind === 'render'
        ? dutch ? 'Dit onderdeel kon niet worden weergegeven. Opgeslagen antwoorden zijn ongewijzigd. Niet-opgeslagen wijzigingen binnen dit onderdeel moet je mogelijk opnieuw invoeren.' : 'This section could not be displayed. Saved answers are unchanged. Unsaved changes inside this section may need to be entered again.'
        : dutch ? 'Dit onderdeel kon niet worden geladen. Je concept blijft bewaard op deze pagina.' : 'This section could not be loaded. Your draft stays on this page.'
      : dutch ? 'Dit onderdeel laden… Je concept blijft bewaard.' : 'Loading this section… Your draft is preserved.'}</p>
    {failed && resource && state.canRetry !== false && <button type="button" className="cp-builder-button cp-builder-button-secondary" onClick={() => resource.retry()}>{dutch ? 'Onderdeel opnieuw laden' : 'Retry loading section'}</button>}
    {failed && resource && state.canRetry === false && <p>{dutch ? 'Ook de herstelversie is niet beschikbaar. Je kunt andere onderdelen blijven gebruiken. Herlaad de pagina niet zolang je niet-opgeslagen werk hebt.' : 'The recovery version is also unavailable. You can continue using other sections. Do not reload this page while you have unsaved work.'}</p>}
  </section>
}
