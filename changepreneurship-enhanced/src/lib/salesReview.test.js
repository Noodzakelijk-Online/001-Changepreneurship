import test from 'node:test'
import assert from 'node:assert/strict'
import { SALES_ENUMS } from './salesCopy.js'
import { isSalesReview, SALES_DATES, SALES_FACTS } from './salesReview.js'
const source = { id: 1, basis: 'a'.repeat(64), description: 'Record-specific observation', condition: 'current', strength: 'DIRECT', collected_at: '2026-09-01', stale_at: '2099-01-01T00:00:00Z' }
const conditions = { ...Object.fromEntries(Object.keys(SALES_ENUMS).map(key => [key,'unknown'])), ...Object.fromEntries([...SALES_DATES,...SALES_FACTS].map(key => [key,''])), record_type: 'process', process_state: 'planned', starts_on: '2026-09-01', observed_on: '2026-09-01', review_on: '2099-01-01', contact_expired: false, price_approval_expired: false, discount_approval_expired: false, review_due: false, send_authorized: false, agreement_executed: false, payment_executed: false, monitoring_active: false }
const row = { id: 'sale', title: 'Reported commercial process', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review this record.', evidence_status: 'current', linked_evidence: [source], dependency_review: { status: 'not_provided', items: [] }, sales_review: conditions }
const review = { kind: 'sales', malformed: false, launch_authorized: false, evaluated_on: '2026-09-20', next_item_id: 'sale', items: [row] }
const withConditions = (patch, rowPatch = {}) => ({ ...review, items: [{ ...row, ...rowPatch, sales_review: { ...conditions, ...patch } }] })
test('sales accepts exactly51 public conditions and rejects incomplete or extra projection fields', () => {
 assert.equal(Object.keys(conditions).length,51)
 assert.equal(isSalesReview(review),true)
 assert.equal(isSalesReview({ ...review, items: [], next_item_id: null }),true)
 for (const key of Object.keys(conditions)) { const value = {...conditions}; delete value[key]; assert.equal(isSalesReview({...review,items:[{...row,sales_review:value}]}),false,key) }
 assert.equal(isSalesReview(withConditions({private_score: 100})),false)
 assert.equal(isSalesReview({...review,private_score:100}),false)
 assert.equal(isSalesReview({...review,items:[{...row,private_score:100}]}),false)
})
test('all10 independent sales enums require literal recognised strings', () => {
 for (const key of Object.keys(SALES_ENUMS)) for (const invalid of [[conditions[key]],{value:conditions[key]},1,null,'authorized']) assert.equal(isSalesReview(withConditions({[key]:invalid})),false,key)
})
test('sales rejects every forged execution flag and mistyped reported fact', () => {
 for (const key of ['send_authorized','agreement_executed','payment_executed','monitoring_active']) assert.equal(isSalesReview(withConditions({[key]:true})),false,key)
 for (const patch of [{proposed_price:100},{contact_scope:null},{payment_on:[]},{contact_expired:'false'}]) assert.equal(isSalesReview(withConditions(patch)),false)
})
test('reported price approval neither supplies discount approval nor establishes payment', () => {
 const patch = {price_approval_status:'reported_approved',price_approved_on:'2026-09-01',price_approval_approver:'Named role',price_approval_scope:'One proposed price',price_approval_origin:'Reported internal note',terms_scope:'EUR per service',proposed_price:'EUR 100',proposed_discount:'',discount_approval_status:'unknown',payment_state:'unknown'}
 assert.equal(isSalesReview(withConditions(patch)),true)
 assert.equal(withConditions(patch).items[0].sales_review.discount_approval_status,'unknown')
 assert.equal(withConditions(patch).items[0].sales_review.payment_state,'unknown')
 assert.equal(isSalesReview(withConditions({...patch,price_approved_on:''})),false)
 assert.equal(isSalesReview(withConditions({...patch,price_approved_on:''},{issues:['sales_price_approval_date_missing']})),true)
})
test('withdrawn or expired contact basis does not silently rewrite a reported payment', () => {
 const patch = {record_type:'opportunity',process_state:'unknown',opportunity_stage:'identified',contact_status:'withdrawn',contact_until:'2026-09-20',contact_expired:true,contact_basis:'Reported prior basis',contact_scope:'One party',contact_origin:'Owner report',payment_state:'reported_received',payment_on:'2026-09-01',payment_observation:'Reported receipt, not independently verified'}
 assert.equal(isSalesReview(withConditions(patch,{issues:['sales_contact_withdrawn','sales_contact_expired']})),true)
 assert.equal(isSalesReview(withConditions(patch)),false)
 assert.equal(isSalesReview(withConditions({...patch,contact_expired:false},{issues:['sales_contact_withdrawn','sales_contact_expired']})),false)
 assert.equal(withConditions(patch).items[0].sales_review.payment_state,'reported_received')
})
test('approval expiry includes its end date and reversed approval dates remain correctable errors', () => {
 for (const prefix of ['price','discount']) {
 const patch = {[prefix+'_approval_until']:'2026-09-20',[prefix+'_approval_expired']:true,[prefix+'_approval_approver']:'Named role',[prefix+'_approval_scope']:'One scope',[prefix+'_approval_origin']:'Owner report',terms_scope:'EUR'}
 const issues = ['sales_'+prefix+'_approval_expired','sales_'+prefix+'_approval_unconfirmed']
 assert.equal(isSalesReview(withConditions(patch,{issues})),true)
 assert.equal(isSalesReview(withConditions(patch)),false)
 const reversed = {...patch,[prefix+'_approved_on']:'2026-09-10',[prefix+'_approval_until']:'2026-09-01'}
 assert.equal(isSalesReview(withConditions(reversed,{issues})),false)
 assert.equal(isSalesReview(withConditions(reversed,{status:'needs_input',issues:[...issues,'sales_'+prefix+'_approval_end_before_approval'],field_errors:{[prefix+'_approval_until']:'Before approval.'}})),true)
 }
})
test('future commercial event dates cannot be presented without their explicit error and review warning', () => {
 for (const [key,issue] of [['agreement_on','sales_agreement_observation_future'],['outcome_on','sales_outcome_observation_future'],['payment_on','sales_payment_observation_future']]) {
 const patch = {[key]:'2099-01-02',record_type:'opportunity',process_state:'unknown',opportunity_stage:'identified',contact_status:'restricted',agreement_scope:'One agreement',agreement_origin:'Reported note',outcome_observation:key === 'outcome_on' ? 'Reported outcome' : '',payment_observation:key === 'payment_on' ? 'Reported payment' : ''}
 // Date alone activates a report; the independent states remain unknown.
 const issues = ['sales_contact_restricted','sales_review_before_event',issue,...(key==='agreement_on'?['sales_agreement_state_unresolved']:[])]
 assert.equal(isSalesReview(withConditions(patch)),false)
 assert.equal(isSalesReview(withConditions(patch,{status:'needs_input',issues,field_errors:{[key]:'Future observation.',review_on:'Before event.'}})),true,key)
 }
})
test('human review cannot predate any reported approval agreement outcome or payment', () => {
 for (const key of ['price_approved_on','discount_approved_on','agreement_on','outcome_on','payment_on']) {
 const patch = {[key]:'2026-09-10',review_on:'2026-09-05',review_due:true,record_type:'opportunity',process_state:'unknown',opportunity_stage:'identified',contact_status:'restricted',agreement_scope:'One agreement',agreement_origin:'Reported note',outcome_observation:key === 'outcome_on' ? 'Reported outcome' : '',payment_observation:key === 'payment_on' ? 'Reported payment' : '',price_approval_approver:'Role',price_approval_scope:'Scope',price_approval_origin:'Note',discount_approval_approver:'Role',discount_approval_scope:'Scope',discount_approval_origin:'Note',terms_scope:'EUR'}
 const issues = ['sales_contact_restricted','sales_review_due','review_due','sales_review_before_event',...(key==='agreement_on'?['sales_agreement_state_unresolved']:[]),...(key.includes('approved')?['sales_'+key.split('_')[0]+'_approval_unconfirmed']:[])]
 assert.equal(isSalesReview(withConditions(patch,{issues})),false)
 assert.equal(isSalesReview(withConditions(patch,{status:'needs_input',issues,field_errors:{review_on:'Before reported event.'}})),true,key)
 }
})
test('process-level signed or paid reports require explicit scope review without silently switching type', () => {
 const patch = {payment_state:'reported_received',payment_on:'2026-09-01',payment_observation:'Owner reported receipt'}
 assert.equal(isSalesReview(withConditions(patch)),false)
 assert.equal(isSalesReview(withConditions(patch,{issues:['sales_record_scope_needs_review']})),true)
 assert.equal(withConditions(patch).items[0].sales_review.record_type,'process')
 const proposed = {agreement_state:'proposed',agreement_scope:'Proposed contract form',agreement_origin:'Draft template'}
 assert.equal(isSalesReview(withConditions(proposed)),true)
})
test('closed and won opportunities keep outcome and agreement conditions independent', () => {
 const patch = {record_type:'opportunity',process_state:'unknown',opportunity_stage:'reported_closed',contact_status:'restricted'}
 assert.equal(isSalesReview(withConditions(patch)),false)
 assert.equal(isSalesReview(withConditions(patch,{issues:['sales_contact_restricted','sales_closed_outcome_unresolved']})),true)
 const won = {...patch,outcome_state:'reported_won',outcome_observation:'Reported accepted result',outcome_on:'2026-09-01'}
 assert.equal(isSalesReview(withConditions(won,{issues:['sales_contact_restricted','sales_won_agreement_needs_review']})),true)
 assert.equal(isSalesReview(withConditions(won,{issues:['sales_contact_restricted']})),false)
})
test('sales partial records and weak sources stay separate without granting current-source status', () => {
 for (const patch of [{strength:'DESK_RESEARCH'},{condition:'stale'},{collected_at:null},{stale_at:null}]) assert.equal(isSalesReview(withConditions({}, {linked_evidence:[{...source,...patch}]})),false)
 assert.equal(isSalesReview(withConditions({}, {evidence_status:'weak',linked_evidence:[{...source,strength:'DESK_RESEARCH',condition:'weak'}],issues:['sales_observation_needs_evidence']})),true)
 const partial = { ...row,id:'partial',status:'needs_input',field_errors:{title:'Required'},evidence_status:'unlinked',linked_evidence:[],issues:['sales_observation_needs_evidence'] }
 assert.equal(isSalesReview({...review,items:[row,partial]}),true)
 assert.equal(partial.linked_evidence.length,0)
})
test('expectation dates are review conditions while malformed dates and impossible timing issues fail closed', () => {
 assert.equal(isSalesReview(withConditions({expected_close_on:'2026-08-01'},{issues:['sales_expected_close_before_start']})),true)
 assert.equal(isSalesReview(withConditions({expected_close_on:'2026-08-01'})),false)
 assert.equal(isSalesReview(withConditions({observed_on:'2026-08-01'},{issues:['sales_observation_before_start']})),true)
 assert.equal(isSalesReview(withConditions({observed_on:'2026-08-01'})),false)
 assert.equal(isSalesReview(withConditions({payment_on:'2026-02-30'})),false)
 assert.equal(isSalesReview(withConditions({}, {issues:['sales_observation_before_start']})),false)
})
