import { createModuleResource } from '../../lib/moduleResource.js'

const requireExports = (module, names) => {
  if (names.some(name => typeof module[name] !== 'function')) throw new TypeError('Incomplete Builder module')
  return module
}
// Keep each literal import in its own callback. Vite 8 can otherwise merge
// conditional preload calls and fetch the recovery graph on the first attempt.
export const createBuilderResource = (primary, fallback, names) => createModuleResource(
  attempt => (attempt === 0 ? primary() : fallback()).then(module => requireExports(module, names)),
  { maxRetries: 1 },
)
export const goalsModule = createBuilderResource(() => import('./VentureGoals'), () => import('./VentureGoals?builder-retry=1'), ['default', 'GoalReview'])
export const foundationsModule = createBuilderResource(() => import('./VentureFoundations'), () => import('./VentureFoundations?builder-retry=1'), ['default'])
