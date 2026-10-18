import test from 'node:test'

test('normalized finding gates observed arithmetic even when a forged response removes every warning',()=>{
 for(const finding of ['unknown','mixed','contradicts']){
  assert.equal(checkQuantity(quantities,{finding}),false,finding)
  const q={...quantities,observed_status:'needs_review',observed_output_per_hour:null}
  assert.equal(checkQuantity(q,{finding},['operations_productivity_needs_evidence']),true,finding)
 }
 for(const finding of [['supports'],{},1,null,'verified'])assert.equal(isOperationsReview(change({finding})),false)
})

test('planning figures cannot be forged when declared demand basis or assumptions are absent',()=>{
 for(const key of ['demand_basis','planning_assumptions']){
  assert.equal(checkQuantity(quantities,{[key]:''}),false,key)
  const withheld={...quantities,planning_status:'needs_input',planned_shortfall_units:null,planned_load_percent:null}
  assert.equal(checkQuantity(withheld,{[key]:''},['operations_planning_quantities_incomplete']),true,key)
 }
})
import assert from 'node:assert/strict'
import { OPERATIONS_ENUMS } from './operationsCopy.js'
import { OPERATIONS_DATES,OPERATIONS_FACTS,OPERATIONS_EXECUTION_FLAGS,isOperationsReview } from './operationsReview.js'
import { operationsDecimal,isOperationsQuantities } from './operationsQuantities.js'
const today='2026-09-20'
const source={id:1,basis:'a'.repeat(64),description:'Scoped direct observation',strength:'DIRECT',condition:'current',collected_at:'2026-09-01',stale_at:'2099-01-01T00:00:00Z'}
const scope={work_scope:'Workshop assembly',output_unit:'Accepted packs',resource_scope:'One team',reporting_window:'September2026'}
const quantities={planning_status:'calculated',observed_status:'calculated',values:{demand_units:'10',capacity_units:'20',observed_output_units:'8',observed_work_hours:'2'},scope,planned_shortfall_units:'0',planned_load_percent:'50.00',observed_output_per_hour:'4.00'}
const conditions={finding:'supports',...Object.fromEntries(OPERATIONS_FACTS.map(key=>[key,'Declared '+key])),...Object.fromEntries(OPERATIONS_DATES.map(key=>[key,'2026-09-01'])),...Object.fromEntries(OPERATIONS_EXECUTION_FLAGS.map(key=>[key,false])),...scope,record_type:'arrangement',resource_state:'reported_available',delivery_state:'reported_delivered',acceptance_state:'reported_accepted',maintenance_state:'reported_completed',control_state:'reported_effective',improvement_state:'reported_result',ends_on:'2099-12-31',review_on:'2099-12-31',maintenance_due_on:'2099-12-31',period_ended:false,review_due:false,quantities}
const row={id:'operations',title:'Scoped operation',status:'needs_review',issues:[],field_errors:{},next_action:'Review scoped declarations.',evidence_status:'current',linked_evidence:[source],dependency_review:{status:'not_provided',items:[]},operations_review:conditions}
const review={kind:'operations',items:[row],evaluated_on:today,next_item_id:'operations',malformed:false,launch_authorized:false}
const change=(patch={},rowPatch={})=>({...review,items:[{...row,...rowPatch,operations_review:{...conditions,...patch}}]})
const clone=value=>structuredClone(value)
const checkQuantity=(value,patch={},issues=[],errors={},evidence='current')=>isOperationsQuantities(value,{...conditions,...patch},evidence,issues,errors,today)
test('operations public review accepts exact46 facts and rejects omitted or unexpected data',()=>{
 assert.equal(Object.keys(conditions).length,46);assert.equal(isOperationsReview(review),true)
 for(const key of Object.keys(conditions)){const value={...conditions};delete value[key];assert.equal(isOperationsReview({...review,items:[{...row,operations_review:value}]}),false,key)}
 for(const extra of [{execution_permission:true},{private_score:0}])assert.equal(isOperationsReview(change(extra)),false)
 assert.equal(isOperationsReview({...review,launch_authorized:true}),false)
 assert.equal(isOperationsReview({...review,private_data:{}}),false)
 assert.equal(isOperationsReview({...review,items:[{...row,private_data:{}}]}),false)
 assert.equal(isOperationsReview({...review,kind:'value_streams'}),false)
})
test('all seven enum axes require recognized strings and four action flags remain strictly false',()=>{
 for(const key of Object.keys(OPERATIONS_ENUMS))for(const invalid of [[conditions[key]],{},0,null,'authorized'])assert.equal(isOperationsReview(change({[key]:invalid})),false,key)
 for(const key of OPERATIONS_EXECUTION_FLAGS)for(const invalid of [true,'false',null,0])assert.equal(isOperationsReview(change({[key]:invalid})),false,key)
})
test('canonical declared decimals preserve zero and exact maximum without floating point',()=>{
 for(const valid of ['0','0.000001','1.000000','1000000000000000','999999999999999.999999'])assert.notEqual(operationsDecimal(valid),null,valid)
 for(const invalid of ['',0,false,null,'01','+1','-1','1e3','1,000','1.',' 1','1 ','1.0000001','1000000000000000.000001'])assert.equal(operationsDecimal(invalid),null,String(invalid))
})
test('server arithmetic is verified exactly and unknown numerical keys or invented scope are rejected',()=>{
 assert.equal(checkQuantity(quantities),true)
 for(const key of ['planned_shortfall_units','planned_load_percent','observed_output_per_hour'])for(const value of ['100',0,false,null,'NaN'])assert.equal(checkQuantity({...quantities,[key]:value}),false,key)
 assert.equal(checkQuantity({...quantities,private_ratio:'1.00'}),false)
 assert.equal(checkQuantity({...quantities,scope:{...scope,output_unit:'Different'}}),false)
 assert.equal(checkQuantity({...quantities,values:{...quantities.values,profit:'12'}}),false)
})
test('planned shortfall and load require their actual diagnostic and exact half-up arithmetic',()=>{
 const q={...quantities,values:{...quantities.values,demand_units:'21.123456',capacity_units:'20'},planned_shortfall_units:'1.123456',planned_load_percent:'105.62'}
 assert.equal(checkQuantity(q),false);assert.equal(checkQuantity(q,{},['operations_planned_shortfall']),true)
 assert.equal(checkQuantity({...q,planned_shortfall_units:'1.123455'},{},['operations_planned_shortfall']),false)
 const round={...quantities,values:{...quantities.values,demand_units:'1',capacity_units:'32'},planned_load_percent:'3.13'}
 assert.equal(checkQuantity(round),true);assert.equal(checkQuantity({...round,planned_load_percent:'3.12'}),false)
})
test('zero capacity gives explicit review and shortfall but never an invented percentage',()=>{
 const q={...quantities,planning_status:'needs_review',values:{...quantities.values,capacity_units:'0'},planned_shortfall_units:'10',planned_load_percent:null}
 assert.equal(checkQuantity(q,{},['operations_capacity_zero','operations_planned_shortfall']),true)
 assert.equal(checkQuantity({...q,planned_load_percent:'0.00'},{},['operations_capacity_zero','operations_planned_shortfall']),false)
 assert.equal(checkQuantity(q,{},['operations_planned_shortfall']),false)
})
test('blank quantities are absent while zero output is an observed quantity and zero hours is invalid',()=>{
 const absent={...quantities,planning_status:'not_provided',observed_status:'not_provided',values:{demand_units:'',capacity_units:'',observed_output_units:'',observed_work_hours:''},planned_shortfall_units:null,planned_load_percent:null,observed_output_per_hour:null}
 assert.equal(checkQuantity(absent),true)
 assert.equal(checkQuantity({...absent,observed_output_per_hour:'0.00'}),false)
 const zero={...quantities,values:{...quantities.values,observed_output_units:'0'},observed_output_per_hour:'0.00'}
 assert.equal(checkQuantity(zero),true)
 const hours={...quantities,observed_status:'needs_input',values:{...quantities.values,observed_work_hours:'0'},observed_output_per_hour:null}
 assert.equal(checkQuantity(hours,{},['operations_hours_zero'],{observed_work_hours:'Must be positive.'}),true)
 assert.equal(checkQuantity(hours),false)
})
test('partial quantity pairs and incomplete scope cannot retain or invent metrics',()=>{
 const q={...quantities,planning_status:'needs_input',values:{...quantities.values,capacity_units:''},planned_shortfall_units:null,planned_load_percent:null}
 assert.equal(checkQuantity(q,{},['operations_planning_quantities_incomplete']),true)
 assert.equal(checkQuantity({...q,planned_shortfall_units:'10'},{},['operations_planning_quantities_incomplete']),false)
 const observed={...quantities,observed_status:'needs_input',values:{...quantities.values,observed_work_hours:''},observed_output_per_hour:null}
 assert.equal(checkQuantity(observed,{},['operations_observed_quantities_incomplete']),true)
 assert.equal(checkQuantity({...observed,observed_status:'calculated',observed_output_per_hour:'8.00'},{},['operations_observed_quantities_incomplete']),false)
})
test('observed ratios require dated current direct evidence and cannot hide contradictory findings',()=>{
 assert.equal(checkQuantity(quantities,{},[],{},'stale'),false)
 assert.equal(checkQuantity(quantities,{observed_on:'2099-01-01'}),false)
 for(const issue of ['mixed_findings','contradiction_reported','finding_not_established','operations_observation_needs_evidence'])assert.equal(checkQuantity(quantities,{},[issue]),false,issue)
 const held={...quantities,observed_status:'needs_review',observed_output_per_hour:null}
 assert.equal(checkQuantity(held,{},['operations_productivity_needs_evidence'],{},'stale'),true)
 assert.equal(checkQuantity({...held,observed_output_per_hour:'4.00'},{},['operations_productivity_needs_evidence'],{},'stale'),false)
})
test('extreme valid decimals and fractional work hours keep exact rounded result strings',()=>{
 const q={...quantities,values:{demand_units:'999999999999999.999999',capacity_units:'0.000001',observed_output_units:'1',observed_work_hours:'8'},planned_shortfall_units:'999999999999999.999998',planned_load_percent:'99999999999999999999900.00',observed_output_per_hour:'0.13'}
 assert.equal(checkQuantity(q,{},['operations_planned_shortfall']),true)
 assert.equal(checkQuantity({...q,observed_output_per_hour:'0.12'},{},['operations_planned_shortfall']),false)
})
test('reported recipient acceptance never rewrites delivery status or suppresses the mismatch',()=>{
 assert.equal(isOperationsReview(change({delivery_state:'planned'})),false)
 const value=change({delivery_state:'planned'},{issues:['operations_acceptance_delivery_review']})
 assert.equal(isOperationsReview(value),true);assert.equal(value.items[0].operations_review.delivery_state,'planned')
 assert.equal(value.items[0].operations_review.acceptance_state,'reported_accepted')
})
test('all six actual event dates need future and review chronology diagnostics',()=>{
 for(const [key,domain] of [['resource_observed_on','resource'],['delivery_on','delivery'],['acceptance_on','acceptance'],['maintenance_on','maintenance'],['control_observed_on','control'],['improvement_on','improvement']]){
  assert.equal(isOperationsReview(change({[key]:'2099-01-01'})),false,key)
  assert.equal(isOperationsReview(change({[key]:'2099-01-01'},{status:'needs_input',field_errors:{[key]:'Future.'},issues:['operations_'+domain+'_future']})),true,key)
  assert.equal(isOperationsReview(change({review_on:'2026-09-01',[key]:'2026-09-02',review_due:true},{status:'needs_input',field_errors:{review_on:'Before event.'},issues:['operations_review_before_event','operations_review_due','review_due']})),true,key)
 }
 assert.equal(isOperationsReview(change({delivery_on:'2026-02-30'})),false)
})
test('unknown states with explicit reported observations still require dates without automatic status changes',()=>{
 const value=change({resource_state:'unknown',resource_observed_on:''},{issues:['operations_resource_observation_missing']})
 assert.equal(isOperationsReview(value),true);assert.equal(value.items[0].operations_review.resource_state,'unknown')
 assert.equal(isOperationsReview(change({resource_state:'unknown',resource_observed_on:''})),false)
})
test('period end and maintenance due are review conditions, not delivery or maintenance execution',()=>{
 const value=change({ends_on:'2026-09-01',period_ended:true,maintenance_due_on:'2026-09-01'},{issues:['operations_period_ended','operations_maintenance_due']})
 assert.equal(isOperationsReview(value),true)
 assert.equal(value.items[0].operations_review.delivery_executed,false)
 assert.equal(isOperationsReview(change({ends_on:'2026-09-01'})),false)
})
test('current evidence cannot contain stale weak undated or privately extended records',()=>{
 for(const patch of [{condition:'stale'},{strength:'DESK_RESEARCH'},{collected_at:null},{stale_at:null},{private_probe:true}])assert.equal(isOperationsReview(change({}, {linked_evidence:[{...source,...patch}]})),false)
 const value=clone(review);value.items[0].dependency_review.items.push({id:'x',type:'depends_on',target_component_id:'value_streams',target_title:'Processes',status:'current',issues:['target_changed']});value.items[0].dependency_review.status='needs_review'
 assert.equal(isOperationsReview(value),false)
})
