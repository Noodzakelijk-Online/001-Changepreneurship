import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { CUSTOMER_SUCCESS_ENUMS, CUSTOMER_SUCCESS_LABELS, CUSTOMER_SUCCESS_SECTIONS_EN, CUSTOMER_SUCCESS_TOPICS } from './customerSuccessCopy.js'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
import { dependencyInputFromComponents, dependencySourceContext, strategyDependencyOptionsValid } from './strategyDependencies.js'
const fields = ['title', ...Object.keys(CUSTOMER_SUCCESS_LABELS)].map(key => ({ key, kind: CUSTOMER_SUCCESS_ENUMS[key] ? 'select' : 'text', label: key, ...(CUSTOMER_SUCCESS_ENUMS[key] ? { options: Object.entries(CUSTOMER_SUCCESS_ENUMS[key]).map(([value, labels]) => ({ value, label: labels[0] })) } : {}) }))
const input = { key: 'customer_success_register', register_type: 'customer_success', dependency_options: [], dependency_connections_writable: true, dependency_malformed_count: 0, sections: [{ key: 'record_and_scope', label: 'Customer context', fields }, { key: 'review_and_connections', label: 'Review', fields: [{ key: 'dependency_relation_ids', kind: 'component_relation_links', label: 'Connections' }] }] }
test('customer success maps all25 separate bilingual original topics through edits and partial records', () => {
 assert.equal(CUSTOMER_SUCCESS_TOPICS.length,25)
 assert.equal(new Set(CUSTOMER_SUCCESS_TOPICS).size,25)
 assert.equal(isDiscoverySchema(input),true)
 for (const key of CUSTOMER_SUCCESS_TOPICS) assert.equal(CUSTOMER_SUCCESS_LABELS[key].length,2,key)
 const register = {items:[{id:'account',...Object.fromEntries(CUSTOMER_SUCCESS_TOPICS.map(key=>[key,'Reported '+key])),record_type:'customer_account'},{id:'partial',title:'Unfinished',record_type:'unknown'}]}
 assert.equal(discoveryDraftView(register,input).needsRepair,false)
 const changed = updateDiscoveryItem(register,'account','title','Revised')
 for (const key of CUSTOMER_SUCCESS_TOPICS) assert.equal(changed.items[0][key],register.items[0][key])
 assert.deepEqual(changed.items[1],register.items[1])
})
test('customer success preserves malformed legacy content and prevents ambiguous removal', () => {
 for (const patch of [{record_type:['customer_account']},{acceptance_state:'approved'},{data_export_and_deletion:{opaque:true}},{onboarding:null},{evidence_links:null},{dependency_relation_ids:['same','same']},{opaque_legacy:{keep:true}}]) {
 const register={items:[{id:'account',...patch}]}
 assert.equal(discoveryDraftView(register,input).needsRepair,true)
 assert.deepEqual(discoveryDraftView(register,input).register,register)
 for(const [key,value] of Object.entries(patch)) assert.deepEqual(updateDiscoveryItem(register,'account','title','Revised').items[0][key],value)
 }
})
test('customer success source connections never fall back to founder onboarding or another component', () => {
 assert.deepEqual(dependencySourceContext('customer_success'),{component:'customer_success',register:'customer_success_register'})
 assert.equal(strategyDependencyOptionsValid(input,'customer_success'),true)
 assert.equal(strategyDependencyOptionsValid(input,'sales'),false)
 assert.equal(dependencyInputFromComponents([{id:'customer_success',inputs:[input]}],'customer_success'),input)
 assert.equal(dependencyInputFromComponents([{id:'sales_operations',inputs:[input]}],'customer_success'),null)
 assert.equal(dependencyInputFromComponents([{id:'onboarding',inputs:[input]}],'customer_success'),null)
 assert.equal(dependencyInputFromComponents([{id:'customer_success',inputs:[input,input]}],'customer_success'),null)
})
test('customer success discloses optional implementation details while keeping saved facts visible', () => {
 const first={key:'record_and_scope',fields:['title','record_type','process_state','accountable_party','customer_scope','offer_scope','version_scope','service_outcome','customer_acceptance','acceptance_state','acceptance_criteria','acceptance_approver','acceptance_scope','acceptance_origin','acceptance_on','acceptance_until'].map(key=>({key}))}
 assert.deepEqual(discoverySectionFields('customer_success',first,{}).primary.map(field=>field.key),['title','record_type','accountable_party','customer_scope','offer_scope','service_outcome'])
 assert.equal(discoverySectionFields('customer_success',first,{acceptance_scope:'A named party accepts a scoped milestone'}).showOptional,true)
 const section={key:'onboarding_and_adoption',fields:['onboarding','implementation','configuration','training','customer_education','activation','adoption'].map(key=>({key}))}
 assert.equal(discoverySectionFields('customer_success',section,{}).optional.length,4)
 assert.equal(discoverySectionFields('customer_success',section,{training:'Existing training plan'}).showOptional,true)
})
test('a new customer-service record keeps optional unknown select defaults collapsed', () => {
 const first={key:'record_and_scope',fields:['title','record_type','process_state','accountable_party','customer_scope','offer_scope','version_scope','service_outcome','customer_acceptance','acceptance_state','acceptance_criteria','acceptance_approver','acceptance_scope','acceptance_origin','acceptance_on','acceptance_until'].map(key=>({key,kind:CUSTOMER_SUCCESS_ENUMS[key]?'select':'text'}))}
 const created={id:'new',title:'',finding:'unknown',evidence_links:[],dependency_relation_ids:[],...Object.fromEntries(Object.keys(CUSTOMER_SUCCESS_ENUMS).map(key=>[key,'unknown']))}
 assert.equal(discoverySectionFields('customer_success',first,created).showOptional,false)
 assert.equal(discoverySectionFields('customer_success',first,{...created,acceptance_state:'proposed'}).showOptional,true)
 assert.equal(discoverySectionFields('customer_success',first,{...created,process_state:'planned'}).showOptional,true)
 assert.equal(discoverySectionFields('customer_success',first,{...created,acceptance_scope:'unknown'}).showOptional,true)
 assert.equal(discoverySectionFields('customer_success',first,{...created,acceptance_on:'2026-09-01'}).showOptional,true)
})
test('all customer-success public question values survive an unrelated edit without borrowing another record', () => {
 const answered={id:'account',title:'Scoped account',...Object.fromEntries(Object.keys(CUSTOMER_SUCCESS_LABELS).map(key=>[key,CUSTOMER_SUCCESS_ENUMS[key]?'unknown':'Saved '+key])),dependency_relation_ids:[],evidence_links:[]}
 const register={items:[answered,{id:'second',title:'Another draft',record_type:'service_case'}]}
 assert.equal(discoveryDraftView(register,input).needsRepair,false)
 const changed=updateDiscoveryItem(register,'account','title','Revised')
 for(const key of Object.keys(CUSTOMER_SUCCESS_LABELS))assert.equal(changed.items[0][key],answered[key],key)
 assert.deepEqual(changed.items[1],register.items[1])
 for(const labels of Object.values(CUSTOMER_SUCCESS_LABELS))assert.ok(labels.every(value=>typeof value==='string' && value.trim()))
})
test('customer success renders guarded independent reports without invoking real privacy or notification operations', () => {
 const ui=readFileSync(new URL('../components/venture/DiscoveryRegisterShell.jsx', import.meta.url), 'utf8') + readFileSync(new URL('../components/venture/discoveryKinds/CustomerSuccessKind.jsx', import.meta.url), 'utf8')
 const output=readFileSync(new URL('../components/venture/CustomerSuccessReview.jsx',import.meta.url),'utf8')
 assert.match(ui,/CUSTOMER_SUCCESS_ENUMS/)
 assert.match(ui,/en: CUSTOMER_SUCCESS_SECTIONS_EN/)
 assert.match(ui,/descriptor.sections\[language\]\?\.\[section.key\]/)
 assert.equal(CUSTOMER_SUCCESS_SECTIONS_EN.record_and_scope,'Record, customer context and outcome')
 assert.match(ui,/sources-\$\{item.id\}/)
 assert.match(output,/if \(!isCustomerSuccessReview\(review\)\)/)
 for(const part of ['acceptance','activation','adoption','issues','renewal','offboarding','privacy']) assert.ok(output.includes('customer-success-'+part+'-'),part)
 assert.doesNotMatch(output,/apiService|Number\(|parseFloat|JSON.stringify|private_kernel|applied_concepts|\/privacy\/|\/onboarding\/|\/notifications\//)
})
