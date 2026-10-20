import test from 'node:test'
import assert from 'node:assert/strict'
import { CUSTOMER_SUCCESS_ENUMS } from './customerSuccessCopy.js'
import { CUSTOMER_SUCCESS_DATES, CUSTOMER_SUCCESS_EXECUTION_FLAGS, CUSTOMER_SUCCESS_FACTS, isCustomerSuccessReview } from './customerSuccessReview.js'
const source={id:1,basis:'a'.repeat(64),description:'Record-specific service observation',condition:'current',strength:'DIRECT',collected_at:'2026-09-01',stale_at:'2099-01-01T00:00:00Z'}
const conditions={...Object.fromEntries(Object.keys(CUSTOMER_SUCCESS_ENUMS).map(key=>[key,'unknown'])),...Object.fromEntries([...CUSTOMER_SUCCESS_DATES,...CUSTOMER_SUCCESS_FACTS].map(key=>[key,''])),...Object.fromEntries(CUSTOMER_SUCCESS_EXECUTION_FLAGS.map(key=>[key,false])),record_type:'customer_account',starts_on:'2026-09-01',observed_on:'2026-09-01',review_on:'2099-01-01',acceptance_expired:false,review_due:false}
const row={id:'customer',title:'Scoped customer relationship',status:'needs_review',issues:[],field_errors:{},next_action:'Review this record.',evidence_status:'current',linked_evidence:[source],dependency_review:{status:'not_provided',items:[]},customer_success_review:conditions}
const review={kind:'customer_success',malformed:false,launch_authorized:false,evaluated_on:'2026-09-20',next_item_id:'customer',items:[row]}
const withConditions=(patch,rowPatch={})=>({...review,items:[{...row,...rowPatch,customer_success_review:{...conditions,...patch}}]})
test('customer success accepts exact43 public conditions and rejects every missing or extra field',()=>{
 assert.equal(Object.keys(conditions).length,43)
 assert.equal(isCustomerSuccessReview(review),true)
 assert.equal(isCustomerSuccessReview({...review,items:[],next_item_id:null}),true)
 for(const key of Object.keys(conditions)){const value={...conditions};delete value[key];assert.equal(isCustomerSuccessReview({...review,items:[{...row,customer_success_review:value}]}),false,key)}
 assert.equal(isCustomerSuccessReview(withConditions({health_score:100})),false)
 assert.equal(isCustomerSuccessReview({...review,private_score:100}),false)
 assert.equal(isCustomerSuccessReview({...review,items:[{...row,private_score:100}]}),false)
})
test('all10 customer-success enums require recognised strings rather than coercible values',()=>{
 for(const key of Object.keys(CUSTOMER_SUCCESS_ENUMS))for(const invalid of [[conditions[key]],{value:conditions[key]},0,null,'executed'])assert.equal(isCustomerSuccessReview(withConditions({[key]:invalid})),false,key)
})
test('all7 real-operation flags stay false even when external completion is reported',()=>{
 const completed={privacy_state:'reported_completed',privacy_request_kind:'deletion',privacy_scope:'One external customer record',privacy_observation:'Owner reported external handling',privacy_on:'2026-09-01',offboarding_state:'reported_completed',offboarding_scope:'One external customer relationship',offboarding_observation:'Owner reported conclusion',offboarding_on:'2026-09-01'}
 const issues=['customer_success_privacy_reported_completed','customer_success_offboarding_reported_completed']
 assert.equal(isCustomerSuccessReview(withConditions(completed,{issues})),true)
 for(const key of CUSTOMER_SUCCESS_EXECUTION_FLAGS)for(const invalid of [true,'false',0,null])assert.equal(isCustomerSuccessReview(withConditions({...completed,[key]:invalid},{issues})),false,key)
 assert.equal(withConditions(completed).items[0].customer_success_review.privacy_deletion_executed,false)
})
test('reported acceptance does not imply activation or adoption',()=>{
 const accepted={acceptance_state:'reported_accepted',acceptance_scope:'Named role accepts one delivery milestone',acceptance_origin:'Owner report',acceptance_on:'2026-09-01'}
 assert.equal(isCustomerSuccessReview(withConditions(accepted)),true)
 assert.equal(withConditions(accepted).items[0].customer_success_review.activation_state,'unknown')
 assert.equal(withConditions(accepted).items[0].customer_success_review.adoption_state,'unknown')
 assert.equal(isCustomerSuccessReview(withConditions({...accepted,acceptance_on:''})),false)
 assert.equal(isCustomerSuccessReview(withConditions({...accepted,acceptance_on:''},{issues:['customer_success_acceptance_observation_missing']})),true)
})
test('expired withdrawn acceptance remains separate from reported active use',()=>{
 const patch={acceptance_state:'withdrawn',acceptance_scope:'One milestone',acceptance_origin:'Owner report',acceptance_until:'2026-09-20',acceptance_expired:true,activation_state:'reported_active',activation_observation:'First use reported',activation_on:'2026-09-01'}
 const issues=['customer_success_acceptance_withdrawn','customer_success_acceptance_expired']
 assert.equal(isCustomerSuccessReview(withConditions(patch,{issues})),true)
 assert.equal(isCustomerSuccessReview(withConditions(patch)),false)
 assert.equal(isCustomerSuccessReview(withConditions({...patch,acceptance_expired:false},{issues})),false)
 assert.equal(withConditions(patch).items[0].customer_success_review.activation_state,'reported_active')
})
test('unknown-state issue observations require their own date and scoped service context',()=>{
 const patch={issue_observation:'Reported interruption',service_target:'Response target, not proof of breach'}
 assert.equal(isCustomerSuccessReview(withConditions(patch)),false)
 assert.equal(isCustomerSuccessReview(withConditions(patch,{issues:['customer_success_issue_observation_missing']})),true)
 assert.equal(isCustomerSuccessReview(withConditions({...patch,service_target:''},{issues:['customer_success_issue_observation_missing']})),false)
 assert.equal(isCustomerSuccessReview(withConditions({...patch,issue_on:'2026-09-01'})),true)
 assert.equal(withConditions(patch).items[0].customer_success_review.issue_state,'unknown')
})
test('planned service states do not become observations or trigger customer data operations',()=>{
 const patch={activation_state:'planned',adoption_state:'planned',renewal_state:'planned',offboarding_state:'planned',offboarding_scope:'One proposed conclusion',privacy_state:'planned',privacy_request_kind:'export',privacy_scope:'Proposed export scope',observed_on:''}
 assert.equal(isCustomerSuccessReview(withConditions(patch)),true)
 assert.equal(withConditions(patch).items[0].customer_success_review.notification_sent,false)
 assert.equal(withConditions(patch).items[0].customer_success_review.privacy_export_executed,false)
})
test('privacy scope and request kind cannot be hidden behind a completion label',()=>{
 const patch={privacy_state:'reported_completed',privacy_on:'2026-09-01',privacy_observation:'External reported operation'}
 const issues=['customer_success_privacy_reported_completed','customer_success_privacy_kind_unknown','customer_success_privacy_context_missing']
 assert.equal(isCustomerSuccessReview(withConditions(patch,{issues})),true)
 assert.equal(isCustomerSuccessReview(withConditions(patch)),false)
 assert.equal(isCustomerSuccessReview(withConditions({...patch,privacy_request_kind:'deletion'},{issues})),false)
 const unknown={privacy_request_kind:'export',privacy_scope:'One customer export',privacy_observation:'External export report',privacy_on:'2026-09-01'}
 assert.equal(isCustomerSuccessReview(withConditions(unknown)),false)
 assert.equal(isCustomerSuccessReview(withConditions(unknown,{issues:['customer_success_privacy_state_unresolved']})),true)
})
function eventPatch(prefix,date){
 return {[prefix+'_on']:date,...(prefix==='acceptance'?{acceptance_scope:'One milestone',acceptance_origin:'Owner report'}:{[prefix+'_observation']:'Reported event'}),...(prefix==='issue'?{service_target:'Response target'}:{}),...(prefix==='offboarding'?{offboarding_scope:'One relationship'}:{}),...(prefix==='privacy'?{privacy_scope:'One external customer request',privacy_request_kind:'export'}:{})}
}
function unknownEventIssues(prefix){
 return prefix==='acceptance'?['customer_success_acceptance_unconfirmed']:prefix==='privacy'?['customer_success_privacy_state_unresolved']:[]
}
test('all7 actual event dates reject future reports without the correct error and chronology warning',()=>{
 for(const prefix of ['acceptance','activation','adoption','issue','renewal','offboarding','privacy']){
 const key=prefix+'_on',patch=eventPatch(prefix,'2099-01-02')
 const issues=[...unknownEventIssues(prefix),'customer_success_'+prefix+'_observation_future','customer_success_review_before_event']
 assert.equal(isCustomerSuccessReview(withConditions(patch)),false)
 assert.equal(isCustomerSuccessReview(withConditions(patch,{status:'needs_input',issues,field_errors:{[key]:'Cannot be future.',review_on:'Before event.'}})),true,prefix)
 }
})
test('human review cannot precede any actual customer event even with current sources',()=>{
 for(const prefix of ['acceptance','activation','adoption','issue','renewal','offboarding','privacy']){
 const patch={...eventPatch(prefix,'2026-09-10'),review_on:'2026-09-05',review_due:true}
 const issues=[...unknownEventIssues(prefix),'customer_success_review_before_event','customer_success_review_due','review_due']
 assert.equal(isCustomerSuccessReview(withConditions(patch,{issues})),false)
 assert.equal(isCustomerSuccessReview(withConditions(patch,{status:'needs_input',issues,field_errors:{review_on:'Before customer event.'}})),true,prefix)
 }
})
test('acceptance expiry cannot predate its event and generic observation dates remain guarded',()=>{
 const patch={acceptance_on:'2026-09-10',acceptance_until:'2026-09-05',acceptance_expired:true,acceptance_scope:'One milestone',acceptance_origin:'Owner report'}
 const issues=['customer_success_acceptance_unconfirmed','customer_success_acceptance_expired','customer_success_acceptance_end_before_event']
 assert.equal(isCustomerSuccessReview(withConditions(patch,{issues})),false)
 assert.equal(isCustomerSuccessReview(withConditions(patch,{status:'needs_input',issues,field_errors:{acceptance_until:'Before acceptance.'}})),true)
 assert.equal(isCustomerSuccessReview(withConditions({observed_on:'2099-01-01'})),false)
 assert.equal(isCustomerSuccessReview(withConditions({observed_on:'2099-01-01'},{status:'needs_input',field_errors:{observed_on:'Future observation.'}})),true)
 assert.equal(isCustomerSuccessReview(withConditions({acceptance_on:'2026-02-30'})),false)
})
test('target dates request review without inferring completion breach or reminders',()=>{
 const patch={target_on:'2026-09-20'}
 assert.equal(isCustomerSuccessReview(withConditions(patch)),false)
 assert.equal(isCustomerSuccessReview(withConditions(patch,{issues:['customer_success_target_review_due']})),true)
 assert.equal(isCustomerSuccessReview(withConditions({target_on:'2026-08-01'},{issues:['customer_success_target_before_start','customer_success_target_review_due']})),true)
 assert.equal(withConditions(patch).items[0].customer_success_review.offboarding_state,'unknown')
 assert.equal(withConditions(patch).items[0].customer_success_review.notification_sent,false)
})
test('process-level actual events need scope reconciliation without rewriting record type',()=>{
 const patch={record_type:'process',process_state:'planned',...eventPatch('privacy','2026-09-01')}
 const issues=['customer_success_privacy_state_unresolved','customer_success_record_scope_needs_review']
 assert.equal(isCustomerSuccessReview(withConditions(patch,{issues})),true)
 assert.equal(isCustomerSuccessReview(withConditions(patch,{issues:['customer_success_privacy_state_unresolved']})),false)
 assert.equal(withConditions(patch).items[0].customer_success_review.record_type,'process')
})
test('source support is record-local and cannot promote weak undated or stale reports to current',()=>{
 for(const patch of [{strength:'DESK_RESEARCH'},{condition:'stale'},{collected_at:null},{stale_at:null}])assert.equal(isCustomerSuccessReview(withConditions({}, {linked_evidence:[{...source,...patch}]})),false)
 const partial={...row,id:'partial',status:'needs_input',field_errors:{title:'Required'},evidence_status:'unlinked',linked_evidence:[],issues:['customer_success_observation_needs_evidence']}
 assert.equal(isCustomerSuccessReview({...review,items:[row,partial]}),true)
 assert.equal(partial.linked_evidence.length,0)
 assert.equal(isCustomerSuccessReview(withConditions({}, {evidence_status:'weak',linked_evidence:[{...source,strength:'DESK_RESEARCH',condition:'weak'}],issues:['customer_success_observation_needs_evidence']})),true)
})
