import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { VALUE_STREAMS_TOPICS, VALUE_STREAMS_LABELS, VALUE_STREAMS_ENUMS } from './valueStreamsCopy.js'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
import { dependencyInputFromComponents, dependencySourceContext, strategyDependencyOptionsValid } from './strategyDependencies.js'
import { getDiscoveryResource } from '../components/venture/discoveryKinds.js'
const fields = Object.keys(VALUE_STREAMS_LABELS).map(key => ({ key, label: VALUE_STREAMS_LABELS[key][0], kind: VALUE_STREAMS_ENUMS[key] ? 'select' : 'text', ...(VALUE_STREAMS_ENUMS[key] ? { options: Object.entries(VALUE_STREAMS_ENUMS[key]).map(([value, labels]) => ({value,label:labels[0]})) } : {}) }))
const input = { key:'value_streams_register',register_type:'value_streams',dependency_options:[],dependency_connections_writable:true,dependency_malformed_count:0,sections:[{key:'scope_and_ownership',label:'Scope',fields},{key:'review_and_connections',label:'Review',fields:[{key:'dependency_relation_ids',kind:'component_relation_links',label:'Connections'}]}] }
test('value streams exposes all18 original topics and preserves every field and separate partial records', () => {
 assert.equal(VALUE_STREAMS_TOPICS.length,18)
 assert.equal(new Set(VALUE_STREAMS_TOPICS).size,18)
 assert.equal(isDiscoverySchema(input),true)
 const item={id:'process',...Object.fromEntries(Object.keys(VALUE_STREAMS_LABELS).map(key=>[key,VALUE_STREAMS_ENUMS[key]?'unknown':'Saved '+key])),evidence_links:[],dependency_relation_ids:[]}
 const saved={items:[item,{id:'partial',title:'Another process',record_type:'unknown'}]}
 assert.equal(discoveryDraftView(saved,input).needsRepair,false)
 const changed=updateDiscoveryItem(saved,'process','title','Changed')
 for(const key of Object.keys(VALUE_STREAMS_LABELS).filter(key=>key!=='title'))assert.equal(changed.items[0][key],item[key])
 assert.deepEqual(changed.items[1],saved.items[1])
 for(const labels of Object.values(VALUE_STREAMS_LABELS))assert.ok(labels.length===2 && labels.every(value=>value.trim()))
})
test('value streams preserves opaque originals and prevents destructive draft removal', () => {
 for(const patch of [{document_state:['reported_in_use']},{automation_state:'authorized'},{input_description:null},{process_controls:{opaque:true}},{evidence_links:null},{dependency_relation_ids:['same','same']},{historical:{keep:0}}]){
  const saved={items:[{id:'process',...patch}]}
  assert.equal(discoveryDraftView(saved,input).needsRepair,true)
  assert.deepEqual(discoveryDraftView(saved,input).register,saved)
  for(const [key,value]of Object.entries(patch))assert.deepEqual(updateDiscoveryItem(saved,'process','title','Changed').items[0][key],value)
 }
})
test('value streams dependencies resolve only their own component and the kind has its own lazy resource', () => {
 assert.deepEqual(dependencySourceContext('value_streams'),{component:'value_streams',register:'value_streams_register'})
 assert.equal(strategyDependencyOptionsValid(input,'value_streams'),true)
 assert.equal(strategyDependencyOptionsValid(input,'customer_success'),false)
 assert.equal(dependencyInputFromComponents([{id:'value_streams',inputs:[input]}],'value_streams'),input)
 assert.equal(dependencyInputFromComponents([{id:'customer_success',inputs:[input]}],'value_streams'),null)
 assert.ok(getDiscoveryResource('value_streams'))
 assert.notEqual(getDiscoveryResource('value_streams'),getDiscoveryResource('customer_success'))
})
test('the initial process view remains concise even with real unknown defaults and preserves answered optional facts', () => {
 const section={key:'scope_and_ownership',fields:['title','record_type','process_category','accountable_party','recipient','value_outcome','start_boundary','end_boundary','variant_scope',...VALUE_STREAMS_TOPICS.slice(0,5)].map(key=>({key,kind:VALUE_STREAMS_ENUMS[key]?'select':'text'}))}
 const created={id:'new',title:'',finding:'unknown',...Object.fromEntries(Object.keys(VALUE_STREAMS_ENUMS).map(key=>[key,'unknown']))}
 const view=discoverySectionFields('value_streams',section,created)
 assert.deepEqual(view.primary.map(field=>field.key),['title','record_type','accountable_party','recipient','value_outcome','start_boundary','end_boundary'])
 assert.equal(view.showOptional,false)
 assert.equal(discoverySectionFields('value_streams',section,{...created,process_category:'management'}).showOptional,true)
 assert.equal(discoverySectionFields('value_streams',section,{...created,variant_scope:'unknown'}).showOptional,true)
})
test('the lazy value-stream editor and strict review contain no workflow execution or provider imports', () => {
 const entry=readFileSync(new URL('../components/venture/discoveryKinds/ValueStreamsKind.jsx',import.meta.url),'utf8')
 const review=readFileSync(new URL('../components/venture/ValueStreamsReview.jsx',import.meta.url),'utf8')
 assert.match(entry,/DiscoveryRegisterShell/)
 assert.match(entry,/VALUE_STREAMS_ENUMS/)
 assert.match(review,/if \(!isValueStreamsReview\(review\)\)/)
 assert.doesNotMatch(review,/apiService|fetch\(|eval\(|Number\(|parseFloat|JSON.stringify|applied_concepts|private_kernel/)
})

test('value-stream styles load with the stable shell, not a shared lazy recovery dependency', () => {
 const shell=readFileSync(new URL('../components/venture/VentureDiscovery.jsx',import.meta.url),'utf8')
 const review=readFileSync(new URL('../components/venture/ValueStreamsReview.jsx',import.meta.url),'utf8')
 assert.match(shell,/import '\.\/ValueStreamsReview\.css'/)
 assert.doesNotMatch(review,/import '\.\/ValueStreamsReview\.css'/)
})
