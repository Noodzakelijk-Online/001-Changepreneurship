import test from 'node:test'
import assert from 'node:assert/strict'
import { OPERATIONS_TOPICS,OPERATIONS_LABELS,OPERATIONS_ENUMS } from './operationsCopy.js'
import { discoveryDraftView,discoverySectionFields,isDiscoverySchema,updateDiscoveryItem } from './discoveryDraft.js'
import { dependencySourceContext,dependencyInputFromComponents } from './strategyDependencies.js'
import { getDiscoveryResource } from '../components/venture/discoveryKinds.js'
const fields=Object.keys(OPERATIONS_LABELS).map(key=>({key,label:OPERATIONS_LABELS[key][0],kind:OPERATIONS_ENUMS[key]?'select':'text',...(OPERATIONS_ENUMS[key]?{options:Object.keys(OPERATIONS_ENUMS[key]).map(value=>({value,label:value}))}:{})}))
const input={key:'operations_register',register_type:'operations',dependency_options:[],dependency_connections_writable:true,dependency_malformed_count:0,sections:[{key:'scope_and_output',label:'Scope',fields},{key:'review_and_connections',label:'Review',fields:[{key:'dependency_relation_ids',label:'Connections',kind:'component_relation_links'}]}]}
test('all21 operations topics and every separate field survive edits and independent partial records',()=>{
 assert.equal(OPERATIONS_TOPICS.length,21);assert.equal(new Set(OPERATIONS_TOPICS).size,21);assert.equal(isDiscoverySchema(input),true)
 const item={id:'ops',...Object.fromEntries(Object.keys(OPERATIONS_LABELS).map(key=>[key,OPERATIONS_ENUMS[key]?'unknown':'Saved '+key])),evidence_links:[],dependency_relation_ids:[]}
 const saved={items:[item,{id:'partial',title:'Another scope'}]}
 assert.equal(discoveryDraftView(saved,input).needsRepair,false)
 const updated=updateDiscoveryItem(saved,'ops','title','Changed')
 for(const key of Object.keys(item).filter(key=>key!=='title'))assert.deepEqual(updated.items[0][key],item[key])
 assert.deepEqual(updated.items[1],saved.items[1])
 for(const labels of Object.values(OPERATIONS_LABELS))assert.ok(labels.length===2&&labels.every(x=>x.trim()))
})
test('opaque operation data stays preserved while invalid decimal text remains correctable',()=>{
 for(const patch of [{demand_units:null},{capacity_units:0},{resource_state:['unknown']},{legacy:{keep:0}},{evidence_links:null}]){
  const saved={items:[{id:'ops',...patch}]};assert.equal(discoveryDraftView(saved,input).needsRepair,true)
  assert.deepEqual(discoveryDraftView(saved,input).register,saved)
 }
 for(const raw of ['1.','1e3','01','-2','0','']){const saved={items:[{id:'ops',demand_units:raw}]};assert.equal(discoveryDraftView(saved,input).needsRepair,false);assert.equal(updateDiscoveryItem(saved,'ops','capacity_units','2').items[0].demand_units,raw)}
})
test('operation references resolve only this component and use an isolated code resource',()=>{
 assert.deepEqual(dependencySourceContext('operations'),{component:'operations_delivery',register:'operations_register'})
 assert.equal(dependencyInputFromComponents([{id:'operations_delivery',inputs:[input]}],'operations'),input)
 assert.equal(dependencyInputFromComponents([{id:'value_streams',inputs:[input]}],'operations'),null)
 assert.ok(getDiscoveryResource('operations'));assert.notEqual(getDiscoveryResource('operations'),getDiscoveryResource('value_streams'))
})
test('new operations records expose six core fields and optional numbers retain explicit zero',()=>{
 const section={key:'scope_and_output',fields:['title','record_type','accountable_party','work_scope','output_unit','recipient','production','service_delivery','fulfilment','starts_on','ends_on'].map(key=>({key,kind:OPERATIONS_ENUMS[key]?'select':'text'}))}
 const item={id:'ops',...Object.fromEntries(Object.keys(OPERATIONS_ENUMS).map(k=>[k,'unknown']))}
 assert.deepEqual(discoverySectionFields('operations',section,item).primary.map(x=>x.key),['title','record_type','accountable_party','work_scope','output_unit','recipient'])
 assert.equal(discoverySectionFields('operations',section,item).showOptional,false)
 assert.equal(discoverySectionFields('operations',section,{...item,production:'Unknown process'}).showOptional,true)
 const quantities={key:'resources_and_planning',fields:[{key:'demand_units',kind:'text'},{key:'capacity_units',kind:'text'}]}
 assert.equal(discoverySectionFields('operations',quantities,{...item,demand_units:'0'}).showOptional,true)
})

