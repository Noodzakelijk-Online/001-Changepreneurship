import test from 'node:test'
import assert from 'node:assert/strict'
import { SUPPLY_CHAIN_SCOPES,SUPPLY_CHAIN_SOURCE_FIELDS,supplyChainEvidenceOccurrences } from './supplyChainDraft.js'
import { discoveryDraftView,isDiscoverySchema,updateDiscoveryItem } from './discoveryDraft.js'
const link={id:1,basis:'a'.repeat(64)}
const fields=SUPPLY_CHAIN_SOURCE_FIELDS.map(key=>({key,label:key,kind:'scoped_evidence_links'}))
const input={key:'supply_chain_register',register_type:'supply_chain',sections:[{key:'scope',label:'Scope',fields:[{key:'title',label:'Name',kind:'text'},...fields]}]}
test('all eleven scoped source fields are first-class schema without inheriting context evidence',()=>{
 assert.equal(SUPPLY_CHAIN_SCOPES.length,11);assert.equal(isDiscoverySchema(input),true)
 const saved={items:[{id:'chain',title:'One supplier',evidence_links:[link],selection_evidence_links:[link]}]}
 const view=discoveryDraftView(saved,input)
 assert.equal(view.needsRepair,false);assert.deepEqual(view.items[0].selection_evidence_links,[link]);assert.deepEqual(view.items[0].delivery_evidence_links,[])
 const next=updateDiscoveryItem(saved,'chain','delivery_evidence_links',[{...link,id:2}])
 assert.deepEqual(next.items[0].selection_evidence_links,[link]);assert.deepEqual(next.items[0].evidence_links,[link])
})
test('malformed or duplicate scoped source references retain originals and mark only that picker invalid',()=>{
 for(const raw of [null,{},[link,link],[{...link,id:0}],[{...link,id:2147483648}],[{...link,basis:'bad'}],[{...link,private:true}],Array.from({length:21},(_,i)=>({...link,id:i+1}))]){
  const saved={items:[{id:'chain',selection_evidence_links:raw,delivery_evidence_links:[link]}]},view=discoveryDraftView(saved,input)
  assert.equal(view.needsRepair,true);assert.deepEqual(view.register,saved);assert.equal(view.invalidLinkFields.get('chain').has('selection_evidence_links'),true)
  assert.equal(view.invalidLinkFields.get('chain').has('delivery_evidence_links'),false)
  assert.deepEqual(updateDiscoveryItem(saved,'chain','title','New').items[0].selection_evidence_links,raw)
 }
})
test('the occurrence limit counts repeated source uses across every scope and record without trimming',()=>{
 const item={id:'chain',evidence_links:Array(20).fill(link),...Object.fromEntries(SUPPLY_CHAIN_SOURCE_FIELDS.map(key=>[key,Array(20).fill(link)]))}
 const register={items:[item,item,item,item,{id:'partial',evidence_links:Array(20).fill(link),selection_evidence_links:Array(20).fill(link)}]}
 assert.equal(supplyChainEvidenceOccurrences(register),1000)
 register.items[4].delivery_evidence_links=[link];assert.equal(supplyChainEvidenceOccurrences(register),1001)
 assert.equal(register.items[0].risk_evidence_links.length,20)
})

