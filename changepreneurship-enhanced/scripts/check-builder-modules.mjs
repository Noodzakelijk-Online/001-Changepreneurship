import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { gzipSync } from 'node:zlib'

const RETRY = '?builder-retry=1'
const REGISTRIES = Object.freeze(['discoveryKinds.js', 'builderModules.js'])
const ENTRY = /^src\/components\/venture\/(?:LegacyVentureDiscovery|VentureGoals|VentureFoundations|discoveryKinds\/[A-Z][A-Za-z0-9]*Kind)\.jsx$/
const BUILDER = 'src/pages/VentureBuilderPage.jsx'
const SINGLETON_NAMES = new Set(['discoveryKinds.js', 'builderModules.js', 'moduleResource.js', 'useModuleResource.js'])
const requireThat = (condition, message) => { if (!condition) throw new Error(message) }
const object = value => value && typeof value === 'object' && !Array.isArray(value)
const isRetry = id => /[?&]builder-retry=1(?:&|$)/.test(id)
const isSingleton = id => /^src\/(?:contexts|services)\//.test(id)
  || SINGLETON_NAMES.has(path.posix.basename(id.split('?')[0]))
  || /node_modules\/(?:react|react-dom|react-router)(?:\/|$)/.test(id)

// These registries deliberately use a small, literal-only import contract.
// Tokenize comments/strings first so examples cannot create phantom entries.
// Never execute the application or accept computed module paths during an audit.
export function parseBuilderEntries(registrySources) {
  const entries = []
  for (const registry of REGISTRIES) {
    const source = registrySources?.[registry]
    requireThat(typeof source === 'string', `Missing Builder registry source: ${registry}`)
    const imports = new Map()
    const tokens = /\/\*[\s\S]*?\*\/|\/\/[^\r\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|\bimport\b/g
    for (const token of source.matchAll(tokens)) {
      if (token[0].startsWith('`')) requireThat(!token[0].includes('${'), `Template expressions are not supported in Builder registries: ${registry}`)
      if (token[0] !== 'import') continue
      const afterImport = source.slice(token.index + token[0].length)
      const call = /^(?:\s|\/\*[\s\S]*?\*\/|\/\/[^\r\n]*(?:\r?\n|$))*\(/.exec(afterImport)
      if (!call) continue // Static import declarations and import.meta are not feature entries.
      const argument = /^\s*(['"])([^'"\\\r\n]+)\1\s*\)/.exec(afterImport.slice(call[0].length))
      requireThat(argument, `Builder imports must use one literal path: ${registry}`)
      const target = argument[2]
      const retry = target.endsWith(RETRY)
      const original = retry ? target.slice(0, -RETRY.length) : target
      const allowed = registry === 'discoveryKinds.js'
        ? /^\.\/(?:LegacyVentureDiscovery|discoveryKinds\/[A-Z][A-Za-z0-9]*Kind)(?:\.jsx)?$/
        : /^\.\/(?:VentureGoals|VentureFoundations)(?:\.jsx)?$/
      requireThat(allowed.test(original), `Builder registry import outside allowlist: ${target}`)
      const entry = 'src/components/venture/' + original.slice(2) + (original.endsWith('.jsx') ? '' : '.jsx')
      const pair = imports.get(entry) || { primary: 0, recovery: 0 }
      pair[retry ? 'recovery' : 'primary'] += 1
      imports.set(entry, pair)
    }
    requireThat(imports.size > 0, `Builder registry contains no literal imports: ${registry}`)
    for (const [entry, pair] of imports) {
      requireThat(pair.primary === 1 && pair.recovery === 1, `Expected exactly one primary/recovery import pair: ${entry}`)
      entries.push(entry)
    }
  }
  requireThat(new Set(entries).size === entries.length, 'Builder registries contain duplicate entries')
  return Object.freeze(entries.sort())
}

// Pure validation permits adversarial fixtures without reading or writing builds.
export function auditBuilderGraph(manifest, graph, readAsset, expectedEntries) {
  requireThat(object(manifest) && object(graph), 'Expected manifest and Rollup graph objects')
  requireThat(Array.isArray(expectedEntries) && expectedEntries.length > 0
    && expectedEntries.every(entry => typeof entry === 'string' && ENTRY.test(entry))
    && new Set(expectedEntries).size === expectedEntries.length, 'Expected unique allowlisted Builder registry entries')
  const retryKeys = Object.keys(manifest).filter(isRetry)
  requireThat(retryKeys.length === expectedEntries.length, 'Unexpected number of recovery entries')
  for (const key of retryKeys) requireThat(expectedEntries.some(entry => key === entry + RETRY), `Unknown recovery entry: ${key}`)
  for (const entry of [BUILDER, 'index.html', ...expectedEntries, ...expectedEntries.map(entry => entry + RETRY)]) {
    requireThat(typeof manifest[entry]?.file === 'string', `Missing manifest entry: ${entry}`)
  }
  for (const [file, chunk] of Object.entries(graph)) {
    requireThat(object(chunk) && Array.isArray(chunk.imports) && Array.isArray(chunk.modules), `Malformed graph chunk: ${file}`)
    requireThat([...chunk.imports, ...chunk.modules].every(value => typeof value === 'string'), `Malformed graph references: ${file}`)
  }
  const closure = (entry, seen = new Set()) => {
    if (seen.has(entry)) return seen
    requireThat(object(graph[entry]), `Missing static dependency: ${entry}`)
    seen.add(entry)
    for (const dependency of graph[entry].imports) closure(dependency, seen)
    return seen
  }
  const eager = closure(manifest[BUILDER].file)
  const main = closure(manifest['index.html'].file)
  const modules = Object.entries(graph).flatMap(([file, chunk]) => chunk.modules.map(id => ({ file, id })))
  const retryModules = modules.filter(({ id }) => isRetry(id))
  requireThat(retryModules.length > 0, 'Recovery graph contains no namespaced source modules')
  const singletonIds = new Set()
  for (const { id } of modules.filter(({ id }) => isSingleton(id))) {
    requireThat(!isRetry(id), `Singleton was duplicated into recovery: ${id}`)
    // Preserve CommonJS virtual-ID query suffixes: those are different modules.
    requireThat(!singletonIds.has(id), `Singleton module appears in multiple chunks: ${id}`)
    singletonIds.add(id)
  }
  for (const { file, id } of retryModules) {
    requireThat(/^src\/(?:components\/venture|lib)\/.+\.jsx?\?builder-retry=1$/.test(id), `Recovery source outside allowlist: ${id}`)
    requireThat(modules.some(module => module.id === id.slice(0, -RETRY.length)), `Recovery source has no original: ${id}`)
    requireThat(!eager.has(file) && !main.has(file), `Recovery chunk loaded eagerly: ${file}`)
  }
  const minus = (left, right) => new Set([...left].filter(value => !right.has(value)))
  const stats = set => {
    if (!readAsset) return { files: set.size }
    let raw = 0, gzip = 0
    for (const file of set) { const content = readAsset(file); raw += content.length; gzip += gzipSync(content).length }
    return { files: set.size, raw, gzip }
  }
  const recoveryFiles = new Set()
  const entries = expectedEntries.map(entry => {
    const primaryFile = manifest[entry].file, recoveryFile = manifest[entry + RETRY].file
    requireThat(primaryFile !== recoveryFile, `Recovery aliases primary entry: ${entry}`)
    const primary = closure(primaryFile), recovery = closure(recoveryFile)
    requireThat([...primary].some(file => graph[file].modules.includes(entry)), `Primary entry source does not match manifest: ${entry}`)
    requireThat([...recovery].some(file => graph[file].modules.includes(entry + RETRY)), `Recovery entry source does not match manifest: ${entry}`)
    requireThat([...recovery].some(file => graph[file].modules.some(isRetry)), `Recovery entry has no alternate source: ${entry}`)
    const sharedLazy = [...recovery].filter(file => primary.has(file) && !eager.has(file))
    requireThat(sharedLazy.length === 0, `Recovery reuses initially lazy primary JS: ${entry}: ${sharedLazy.join(', ')}`)
    const added = minus(recovery, eager)
    for (const file of added) recoveryFiles.add(file)
    return { entry, primaryFile, recoveryFile, primaryAdded: stats(minus(primary, eager)), recoveryAdded: stats(added) }
  })
  return {
    entryPairs: entries.length, graphChunks: Object.keys(graph).length,
    retryModules: retryModules.length, singletonModules: singletonIds.size,
    mainStatic: stats(main), builderStatic: stats(eager), builderAddedAfterMain: stats(minus(eager, main)),
    recoveryOnly: stats(recoveryFiles), entries,
  }
}

export function inspectBuilderBuild(directory) {
  const root = path.resolve(directory)
  const read = relative => {
    requireThat(typeof relative === 'string' && !path.isAbsolute(relative), 'Build asset path must be relative')
    const file = path.resolve(root, relative)
    requireThat(file.startsWith(root + path.sep), `Build asset escapes directory: ${relative}`)
    return readFileSync(file)
  }
  const sourceRoot = fileURLToPath(new URL('../src/components/venture/', import.meta.url))
  const sources = Object.fromEntries(REGISTRIES.map(registry => [registry, readFileSync(path.join(sourceRoot, registry), 'utf8')]))
  return auditBuilderGraph(JSON.parse(read('.vite/manifest.json')), JSON.parse(read('.vite/builder-module-graph.json')), read, parseBuilderEntries(sources))
}

// Importing the module is side-effect free; only direct CLI invocation reads files.
if (process.argv[1] && pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url) {
  try {
    requireThat(process.argv.length === 3, `Usage: node ${path.basename(fileURLToPath(import.meta.url))} <external-build-directory>`)
    console.log(JSON.stringify(inspectBuilderBuild(process.argv[2]), null, 2))
  } catch (error) {
    console.error(error.message)
    process.exitCode = 1
  }
}
