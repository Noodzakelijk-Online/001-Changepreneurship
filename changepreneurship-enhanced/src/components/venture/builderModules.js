import { createModuleResource } from '../../lib/moduleResource'

const requireExports = (module, names) => {
  if (names.some(name => typeof module[name] !== 'function')) throw new TypeError('Incomplete Builder module')
  return module
}
export const goalsModule = createModuleResource(attempt => (attempt === 0 ? import('./VentureGoals') : import('./VentureGoals?builder-retry=1')).then(module => requireExports(module, ['default', 'GoalReview'])), { maxRetries: 1 })
export const foundationsModule = createModuleResource(attempt => (attempt === 0 ? import('./VentureFoundations') : import('./VentureFoundations?builder-retry=1')).then(module => requireExports(module, ['default'])), { maxRetries: 1 })
