import { readFile } from 'node:fs/promises'
import path from 'node:path'

const retryQuery = /[?&]builder-retry=1(?=&|$)/
export const withoutRetry = id => {
  if (!id?.includes('?')) return id
  const separator = id.indexOf('?')
  const query = id.slice(separator + 1).split('&').filter(value => value !== 'builder-retry=1').join('&')
  return id.slice(0, separator) + (query ? `?${query}` : '')
}
const singletons = new Set(['discoveryKinds.js', 'builderModules.js', 'moduleResource.js', 'useModuleResource.js'])

export function isRetryableBuilderFile(id, root) {
  const relative = path.relative(root, id.split('?')[0]).replaceAll('\\', '/')
  return /^(?:src\/components\/venture|src\/lib)\/.+\.jsx?$/.test(relative)
    && !singletons.has(path.basename(relative))
}

// One explicit fallback graph, not runtime URL construction or arbitrary imports.
// Contexts, API clients, React/router and resource caches keep their original IDs.
export default function builderRetryPlugin() {
  let root
  let audit = false
  return {
    name: 'changepreneurship-builder-retry',
    enforce: 'pre',
    configResolved(config) { root = config.root; audit = process.env.CP_BUILDER_GRAPH === '1' && Boolean(config.build?.manifest) },
    async resolveId(source, importer) {
      if (!retryQuery.test(source) && !retryQuery.test(importer || '')) return null
      const resolved = await this.resolve(withoutRetry(source), withoutRetry(importer), { skipSelf: true })
      if (!resolved || resolved.external || !isRetryableBuilderFile(resolved.id, root)) return resolved
      const id = withoutRetry(resolved.id)
      return { ...resolved, id: `${id}${id.includes('?') ? '&' : '?'}builder-retry=1` }
    },
    async load(id) {
      if (retryQuery.test(id) && isRetryableBuilderFile(id, root)) return readFile(id.split('?')[0], 'utf8')
      return null
    },
    generateBundle: {
      order: 'post',
      handler(_options, bundle) {
        if (!audit) return
        const graph = Object.fromEntries(Object.values(bundle).filter(item => item.type === 'chunk').map(chunk => [chunk.fileName, { imports: chunk.imports, dynamicImports: chunk.dynamicImports, modules: Object.keys(chunk.modules).map(id => id.replaceAll('\\', '/').replace(root.replaceAll('\\', '/') + '/', '')) }]))
        this.emitFile({ type: 'asset', fileName: '.vite/builder-module-graph.json', source: JSON.stringify(graph, null, 2) })
      },
    },
  }
}
