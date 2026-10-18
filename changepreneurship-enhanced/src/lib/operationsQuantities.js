const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value)
const exact=(value,keys)=>object(value)&&Object.keys(value).length===keys.length&&keys.every(key=>Object.hasOwn(value,key))
export const OPERATION_QUANTITY_FIELDS=['demand_units','capacity_units','observed_output_units','observed_work_hours']
export const OPERATION_QUANTITY_SCOPE=['work_scope','output_unit','resource_scope','reporting_window']
const keys=['planning_status','observed_status','values','scope','planned_shortfall_units','planned_load_percent','observed_output_per_hour']
const statuses=['not_provided','needs_input','needs_review','calculated']
const SCALE=1000000n
export function operationsDecimal(value){
 if(typeof value!=='string'||value.length>40||!/^(0|[1-9][0-9]*)(?:\.[0-9]{1,6})?$/.test(value))return null
 const [whole,fraction='']=value.split('.')
 const amount=BigInt(whole)*SCALE+BigInt(fraction.padEnd(6,'0'))
 return amount<=1000000000000000n*SCALE?amount:null
}
const fixedRatio=(numerator,denominator,multiplier=1n)=>{
 const scaled=numerator*multiplier*100n
 const rounded=(scaled*2n+denominator)/(denominator*2n)
 return (rounded/100n).toString()+'.'+(rounded%100n).toString().padStart(2,'0')
}
const trimmed=value=>{
 const whole=(value/SCALE).toString(),fraction=(value%SCALE).toString().padStart(6,'0').replace(/0+$/,'')
 return whole+(fraction?'.'+fraction:'')
}
// Verify the server projection using exact integer units; never derive a second
// displayed result or convert declared numeric strings through binary floats.
export function isOperationsQuantities(value,conditions,evidenceStatus,issues,errors,evaluatedOn){
 if(!exact(value,keys)||!statuses.includes(value.planning_status)||!statuses.includes(value.observed_status)
 ||!exact(value.values,OPERATION_QUANTITY_FIELDS)||!exact(value.scope,OPERATION_QUANTITY_SCOPE)
 ||!OPERATION_QUANTITY_FIELDS.every(key=>typeof value.values[key]==='string'&&(value.values[key]===''||operationsDecimal(value.values[key])!==null))
 ||!OPERATION_QUANTITY_SCOPE.every(key=>typeof value.scope[key]==='string'&&value.scope[key].length<=2000&&value.scope[key]===conditions[key]))return false
 const {demand_units:demand,capacity_units:capacity,observed_output_units:output,observed_work_hours:hours}=value.values
 const planned=Boolean(demand||capacity),observed=Boolean(output||hours),completeScope=OPERATION_QUANTITY_SCOPE.every(key=>value.scope[key].trim())
 const planningComplete=Boolean(demand&&capacity&&completeScope&&conditions.demand_basis&&conditions.planning_assumptions)
 if(!planned&&(value.planning_status!=='not_provided'||value.planned_shortfall_units!==null||value.planned_load_percent!==null))return false
 if(!observed&&(value.observed_status!=='not_provided'||value.observed_output_per_hour!==null))return false
 if(planned&&value.planning_status==='not_provided'||observed&&value.observed_status==='not_provided')return false
 if(issues.includes('operations_planning_quantities_incomplete')!==(value.planning_status==='needs_input'))return false
 if(planned&&!planningComplete&&value.planning_status!=='needs_input')return false
 if(planningComplete&&value.planning_status==='needs_input')return false
 if(value.planning_status==='needs_input'&&(value.planned_shortfall_units!==null||value.planned_load_percent!==null))return false
 if(['calculated','needs_review'].includes(value.planning_status)){
  if(!planningComplete)return false
  const d=operationsDecimal(demand),c=operationsDecimal(capacity)
  if(value.planned_shortfall_units!==trimmed(d>c?d-c:0n))return false
  if(c===0n){if(value.planning_status!=='needs_review'||value.planned_load_percent!==null||!issues.includes('operations_capacity_zero'))return false}
  else if(value.planning_status!=='calculated'||value.planned_load_percent!==fixedRatio(d,c,100n))return false
  if(issues.includes('operations_planned_shortfall')!==(d>c))return false
 }
 if(issues.includes('operations_capacity_zero')!==(value.planning_status==='needs_review'))return false
 if(!['calculated','needs_review'].includes(value.planning_status)&&issues.includes('operations_planned_shortfall'))return false
 const observedComplete=Boolean(output&&hours&&completeScope&&conditions.observed_on&&conditions.observed_on<=evaluatedOn&&conditions.measurement_method&&conditions.observation_limits)
 const zeroHours=Boolean(observed&&hours&&operationsDecimal(hours)===0n)
 if(issues.includes('operations_hours_zero')!==zeroHours)return false
 if(issues.includes('operations_observed_quantities_incomplete')!==(observed&&!zeroHours&&!observedComplete))return false
 if(issues.includes('operations_productivity_needs_evidence')!==(value.observed_status==='needs_review'))return false
 if(observed&&!observedComplete&&value.observed_status!=='needs_input')return false
 if(observedComplete&&!zeroHours&&value.observed_status==='needs_input')return false
 if(observedComplete&&!zeroHours&&value.observed_status!==(evidenceStatus==='current'&&conditions.finding==='supports'?'calculated':'needs_review'))return false
 if(value.observed_status==='calculated'){
  if(!observedComplete||evidenceStatus!=='current'||conditions.finding!=='supports'||operationsDecimal(hours)===0n)return false
  if(['mixed_findings','contradiction_reported','finding_not_established','operations_observation_finding_missing','operations_observation_needs_evidence'].some(issue=>issues.includes(issue)))return false
  if(value.observed_output_per_hour!==fixedRatio(operationsDecimal(output),operationsDecimal(hours)))return false
 }else if(value.observed_output_per_hour!==null)return false
 if(observed&&hours&&operationsDecimal(hours)===0n&&(value.observed_status!=='needs_input'||!Object.hasOwn(errors,'observed_work_hours')||!issues.includes('operations_hours_zero')))return false
 return true
}
