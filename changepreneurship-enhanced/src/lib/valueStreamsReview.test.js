import test from 'node:test'
import assert from 'node:assert/strict'
import { VALUE_STREAMS_ENUMS } from './valueStreamsCopy.js'
import { VALUE_STREAMS_DATES, VALUE_STREAMS_EXECUTION_FLAGS, VALUE_STREAMS_FACTS, isValueStreamsReview } from './valueStreamsReview.js'
const source={id:1,basis:'a'.repeat(64),description:'Scoped process observation',condition:'current',strength:'DIRECT',collected_at:'2026-09-01',stale_at:'2099-01-01T00:00:00Z'}
const conditions={...Object.fromEntries(VALUE_STREAMS_FACTS.map(key=>[key,'Recorded '+key])),...Object.fromEntries(VALUE_STREAMS_DATES.map(key=>[key,'2026-09-01'])),...Object.fromEntries(VALUE_STREAMS_EXECUTION_FLAGS.map(key=>[key,false])),record_type:'process',process_category:'customer_facing',document_state:'reported_reviewed',automation_state:'manual',control_state:'reported_tested',exception_state:'not_observed',improvement_state:'reported_result',ends_on:'2099-12-31',review_on:'2099-12-31',effective_period_ended:false,review_due:false}
const row={id:'process',title:'Scoped process account',status:'needs_review',issues:[],field_errors:{},next_action:'Review this account.',evidence_status:'current',linked_evidence:[source],dependency_review:{status:'not_provided',items:[]},value_streams_review:conditions}
const review={kind:'value_streams',malformed:false,launch_authorized:false,evaluated_on:'2026-09-20',next_item_id:'process',items:[row]}
const change=(patch,rowPatch={})=>({...review,items:[{...row,...rowPatch,value_streams_review:{...conditions,...patch}}]})
test('value streams accepts exactly39 public conditions and fails closed for missing or unexpected payload data',()=>{
 assert.equal(Object.keys(conditions).length,39)
 assert.equal(isValueStreamsReview(review),true)
 assert.equal(isValueStreamsReview({...review,items:[],next_item_id:null}),true)
 for(const key of Object.keys(conditions)){const value={...conditions};delete value[key];assert.equal(isValueStreamsReview({...review,items:[{...row,value_streams_review:value}]}),false,key)}
 for(const patch of [{process_score:100},{workflow_executed:true}])assert.equal(isValueStreamsReview(change(patch)),false)
 assert.equal(isValueStreamsReview({...review,private_result:{score:100}}),false)
 assert.equal(isValueStreamsReview({...review,items:[{...row,private_result:100}]}),false)
 assert.equal(isValueStreamsReview({...review,kind:'customer_success'}),false)
 assert.equal(isValueStreamsReview({...review,malformed:true}),false)
 assert.equal(isValueStreamsReview({...review,launch_authorized:true}),false)
})
test('all7 process enums require recognized strings instead of array object or number coercion',()=>{
 for(const key of Object.keys(VALUE_STREAMS_ENUMS))for(const invalid of [[conditions[key]],{value:conditions[key]},0,null,'executed'])assert.equal(isValueStreamsReview(change({[key]:invalid})),false,key)
})
test('reported automation and control effectiveness never authorize or execute work',()=>{
 const patch={automation_state:'reported_automated',control_state:'reported_effective'}
 assert.equal(isValueStreamsReview(change(patch)),true)
 for(const key of VALUE_STREAMS_EXECUTION_FLAGS)for(const invalid of [true,'false',null,0])assert.equal(isValueStreamsReview(change({...patch,[key]:invalid})),false,key)
 assert.equal(change(patch).items[0].value_streams_review.workflow_executed,false)
})
test('independent unknown states remain visible when observations exist and require date/context review',()=>{
 for(const [state,observation,date,issue] of [
 ['control_state','control_observation','control_observed_on','control_observation_missing'],
 ['exception_state','exception_observation','exception_observed_on','exception_observation_missing'],
 ['improvement_state','improvement_result','improvement_observed_on','improvement_observation_missing']]){
  assert.equal(isValueStreamsReview(change({[state]:'unknown'})),true,state)
  assert.equal(isValueStreamsReview(change({[state]:'unknown',[date]:''})),false,state)
  assert.equal(isValueStreamsReview(change({[state]:'unknown',[date]:''},{issues:['value_streams_'+issue]})),true,state)
  assert.equal(change({[state]:'unknown'}).items[0].value_streams_review[state],'unknown')
  assert.ok(change({[state]:'unknown'}).items[0].value_streams_review[observation])
 }
 assert.equal(isValueStreamsReview(change({document_state:'unknown'})),false)
 assert.equal(isValueStreamsReview(change({document_state:'unknown'},{issues:['value_streams_document_state_unresolved']})),true)
 assert.equal(isValueStreamsReview(change({automation_state:'unknown'},{issues:['value_streams_automation_state_unresolved']})),true)
})
test('planning alone remains a partial account without invented observations or operational readiness',()=>{
 const patch={...Object.fromEntries(VALUE_STREAMS_FACTS.map(key=>[key,''])),...Object.fromEntries(VALUE_STREAMS_DATES.map(key=>[key,''])),record_type:'process',process_category:'support',document_state:'draft',automation_state:'planned',control_state:'planned',exception_state:'unknown',improvement_state:'proposed',review_on:'2099-12-31',effective_on:'2099-01-01'}
 const issues=['value_streams_document_context_missing','value_streams_automation_context_missing','value_streams_improvement_context_missing']
 assert.equal(isValueStreamsReview(change(patch,{issues,evidence_status:'unlinked',linked_evidence:[]})),true)
 assert.equal(change(patch).items[0].value_streams_review.control_verified,false)
})
test('each actual review or observation date requires its own future error and cannot hide behind current sources',()=>{
 for(const key of ['document_reviewed_on','control_observed_on','exception_observed_on','improvement_observed_on']){
  const patch={[key]:'2099-01-01'}
  assert.equal(isValueStreamsReview(change(patch)),false,key)
  const issue='value_streams_'+key.slice(0,-3)+'_future'
  assert.equal(isValueStreamsReview(change(patch,{status:'needs_input',issues:[issue],field_errors:{[key]:'Future report.'}})),true,key)
 }
 assert.equal(isValueStreamsReview(change({observed_on:'2099-01-01'})),false)
 assert.equal(isValueStreamsReview(change({observed_on:'2099-01-01'},{status:'needs_input',field_errors:{observed_on:'Future report.'}})),true)
 assert.equal(isValueStreamsReview(change({document_reviewed_on:'2026-02-30'})),false)
})

test('auxiliary document review facts cannot hide unresolved status or missing document context',()=>{
 const blank={...Object.fromEntries(VALUE_STREAMS_FACTS.map(key=>[key,''])),...Object.fromEntries(VALUE_STREAMS_DATES.map(key=>[key,''])),document_state:'unknown',automation_state:'manual',control_state:'unknown',exception_state:'unknown',improvement_state:'unknown',review_on:'2099-12-31'}
 for(const key of ['review_basis','review_scope']){
  const patch={...blank,[key]:'Declared document review context'}
  assert.equal(isValueStreamsReview(change(patch)),false,key)
  assert.equal(isValueStreamsReview(change(patch,{issues:['value_streams_document_context_missing','value_streams_document_state_unresolved']})),true,key)
 }
})

test('a rollback-only proposal requires improvement context without inventing an observed result',()=>{
 const blank={...Object.fromEntries(VALUE_STREAMS_FACTS.map(key=>[key,''])),...Object.fromEntries(VALUE_STREAMS_DATES.map(key=>[key,''])),document_state:'unknown',automation_state:'manual',control_state:'unknown',exception_state:'unknown',improvement_state:'unknown',review_on:'2099-12-31',rollback_plan:'Human-reviewed rollback proposal'}
 assert.equal(isValueStreamsReview(change(blank)),false)
 assert.equal(isValueStreamsReview(change(blank,{issues:['value_streams_improvement_context_missing']})),true)
 assert.equal(change(blank).items[0].value_streams_review.improvement_state,'unknown')
})

test('partial measurement metadata requires context without treating the plan as an observation',()=>{
 const blank={...Object.fromEntries(VALUE_STREAMS_FACTS.map(key=>[key,''])),...Object.fromEntries(VALUE_STREAMS_DATES.map(key=>[key,''])),document_state:'unknown',automation_state:'manual',control_state:'unknown',exception_state:'unknown',improvement_state:'unknown',review_on:'2099-12-31'}
 for(const key of ['measurement_definition','measurement_window']){
  const patch={...blank,[key]:'Proposed measurement context'}
  assert.equal(isValueStreamsReview(change(patch)),false,key)
  assert.equal(isValueStreamsReview(change(patch,{issues:['value_streams_measurement_context_missing']})),true,key)
 }
})
test('human review chronology and declared period boundaries are explicit without automatic state changes',()=>{
 for(const key of ['document_reviewed_on','control_observed_on','exception_observed_on','improvement_observed_on']){
  const patch={[key]:'2026-09-10',review_on:'2026-09-05',review_due:true}
  const issues=['value_streams_review_before_event','value_streams_review_due','review_due']
  assert.equal(isValueStreamsReview(change(patch,{issues})),false)
  assert.equal(isValueStreamsReview(change(patch,{issues,status:'needs_input',field_errors:{review_on:'Before reported event.'}})),true,key)
 }
 const patch={ends_on:'2026-08-31',effective_period_ended:true}
 const issues=['value_streams_end_before_effective','value_streams_observation_after_end','value_streams_effective_period_ended']
 assert.equal(isValueStreamsReview(change(patch,{issues,status:'needs_input',field_errors:{ends_on:'Before effective date.'}})),true)
 assert.equal(isValueStreamsReview(change({...patch,effective_period_ended:false},{issues,status:'needs_input',field_errors:{ends_on:'Before effective date.'}})),false)
 assert.equal(change(patch).items[0].value_streams_review.document_state,'reported_reviewed')
 assert.equal(isValueStreamsReview(change({effective_on:'2099-01-01'},{issues:['value_streams_observation_before_effective']})),true)
})
test('superseded and retired documents ask for review without changing other declared states',()=>{
 for(const state of ['superseded','retired']){
  assert.equal(isValueStreamsReview(change({document_state:state})),false)
  assert.equal(isValueStreamsReview(change({document_state:state},{issues:['value_streams_document_'+state]})),true)
  assert.equal(change({document_state:state}).items[0].value_streams_review.control_state,'reported_tested')
 }
})
test('process source and dependency projections reject false-current reports and hidden extra keys',()=>{
 for(const patch of [{condition:'stale'},{strength:'DESK_RESEARCH'},{collected_at:null},{stale_at:null},{private_score:1}])assert.equal(isValueStreamsReview(change({},{linked_evidence:[{...source,...patch}]})),false)
 const weakIssues=['value_streams_observation_needs_evidence','value_streams_document_review_needs_evidence']
 assert.equal(isValueStreamsReview(change({},{evidence_status:'weak',linked_evidence:[{...source,condition:'weak',strength:'INDIRECT'}],issues:weakIssues})),true)
 assert.equal(isValueStreamsReview(change({},{evidence_status:'weak',linked_evidence:[{...source,condition:'weak',strength:'INDIRECT'}]})),false)
 assert.equal(isValueStreamsReview(change({},{dependency_review:{status:'not_provided',items:[],approved:true}})),false)
 const dependency={id:'link',type:'depends_on',target_component_id:'business_model',target_title:'Business model',status:'current',issues:[]}
 assert.equal(isValueStreamsReview(change({},{dependency_review:{status:'needs_review',items:[dependency]}})),true)
 assert.equal(isValueStreamsReview(change({},{dependency_review:{status:'needs_review',items:[{...dependency,private_basis:'hidden'}]}})),false)
 assert.equal(isValueStreamsReview({...review,next_item_id:'missing'}),false)
 assert.equal(isValueStreamsReview({...review,items:[row,row]}),false)
})
