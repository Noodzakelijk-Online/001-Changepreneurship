import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.OPERATIONS_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires isolated loopback OPERATIONS_API_BASE')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(API + '/health')).status(), { timeout: 30000 }).toBe(200) })
const TOPICS = ["production","service_delivery","fulfilment","scheduling","capacity","demand_planning","resource_planning","work_allocation","facilities","equipment","maintenance","inventory","logistics","delivery_confirmation","operational_controls","exception_handling","operational_documentation","productivity","cost_control","operational_performance","continuous_improvement"]
const FALSE_FLAGS = ['delivery_executed','resource_reserved','inventory_updated','automation_authorized']
const common = { current_state:'Synthetic operations definition', desired_state:'Separate intended work from reported outcomes', accountable_owner:'Synthetic founder', key_assumption:'An operating arrangement does not execute any work' }
const legacy = { historical_process: { keep:true, zero:0 }, historical_steps:['retain',null,false] }
const component = data => data.components.find(row => row.id === 'operations_delivery')
const schema = data => component(data).inputs.find(row => row.key === 'operations_register')
async function json(response, status=200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function reveal(control) { await expect(control).toBeAttached(); for(const group of await control.locator('xpath=ancestor::details').all()) if(await group.getAttribute('open')===null) await group.locator(':scope > summary').click() }
async function seed(request) {
 const username='operation_'+randomUUID().slice(0,10)
 const account=await json(await request.post(API+'/auth/register',{data:{username,password:'Synthetic-'+randomUUID()+'!',email:username+'@example.test'}}),201)
 const headers={Authorization:'Bearer '+account.session_token}
 await json(await request.post(API+'/v1/onboarding/intake',{headers,data:{starting_point:'vague_idea',answers:{q_problem:common.current_state,q_who:'Volunteer coordinators',q_evidence:'customerConversations',q_runway:'sixPlusMonths',q_time:'fifteenPlusHours',q_fear:'Mistaking process plans for executed work',q_regulatory:'no'}}}),201)
 await json(await request.post(API+'/v1/evidence',{headers,data:{evidence_type:'document_upload',strength:'DIRECT',description:'Synthetic operations observation',collected_at:'2026-09-01'}}),201)
 const source=(await json(await request.get(API+'/v1/venture-builder/foundations',{headers}))).evidence_options.find(row=>row.description==='Synthetic operations observation')
 const catalogue=()=>request.get(API+'/v1/venture-builder/components',{headers}).then(json)
 const before=component(await catalogue())
 await json(await request.put(API+'/v1/venture-builder/components/operations_delivery',{headers,data:{base_version:before.state.version,inputs:{...common,...legacy}}}))
 const graph=await json(await request.get(API+'/v1/venture-builder/components/operations_delivery/connections',{headers}))
 const relation={id:randomUUID(),type:'depends_on',target_component_id:'value_streams',rationale:'A process supports a customer outcome without inheriting acceptance or authority',review_on:'2099-12-31',reviewed_basis:graph.targets.find(row=>row.component_id==='value_streams').basis}
 await json(await request.put(API+'/v1/venture-builder/components/operations_delivery/connections',{headers,data:{base_version:graph.base_version,relations:[relation]}}))
 const platformState=async()=>({
  onboarding:await json(await request.get(API+'/v1/onboarding/snapshot',{headers})),
  notifications:await json(await request.get(API+'/v1/notifications',{headers})),
  reminders:await json(await request.get(API+'/v1/notifications/reminders',{headers})),
 })
 return {token:account.session_token,headers,catalogue,source,relation,platformState}
}
for(const width of [390,1440]) test('operations preserves operations reports and quantities without executing work at '+width+'px',async({page,request},info)=>{
 const {token,headers,catalogue,source,relation,platformState}=await seed(request)
 const platformBefore=await platformState()
 await page.setViewportSize({width,height:1000})
 const errors=[],prohibited=[],conflicts=[]
 page.on('pageerror',error=>errors.push(error.message))
 page.on('console',message=>{if(message.type()==='error'&&!message.text().includes('409'))errors.push(message.text())})
 page.on('response',response=>{if(response.status()===409)conflicts.push(response.url())})
 await page.route('**/*',route=>{
  const request=route.request(),url=new URL(request.url())
  const mutation=/\/api\/v1\/(?:privacy|onboarding\/intake|notifications\/.*)/.test(url.pathname)&&request.method()!=='GET'
  if((url.protocol.startsWith('http')&&!['127.0.0.1','localhost'].includes(url.hostname))||mutation||/checkout|refund|\/execute|\/publish|\/api\/ai\/|\/privacy\/(?:export|delete-account)|\/onboarding\/export/.test(url.pathname)){
   prohibited.push(request.method()+' '+url.origin+url.pathname);return route.abort()
  }
  return route.continue()
 })
 await page.addInitScript(value=>{sessionStorage.setItem('changepreneurship_session_token',value);localStorage.setItem('cp_locale','en')},token)
 await page.goto('/venture-builder');await expect(page).toHaveTitle(/Changepreneurship/)
 await chooseBuilderComponent(page,'operations_delivery')
 const form=page.getByTestId('analysis-form'),panel=page.getByTestId('operations-register')
 await expect(panel).toBeVisible()
 await panel.getByRole('button',{name:'Add operations record',exact:true}).click()
 await expect(panel.getByTestId('operations-scope_and_output-details')).not.toHaveAttribute('open','')
 await expect(panel.locator('[id$="-production"]')).toBeHidden()
 await panel.scrollIntoViewIfNeeded();await page.screenshot({path:info.outputPath('operations-start-'+width+'.png')})
 const fields=schema(await catalogue()).sections.flatMap(section=>section.fields).filter(field=>['text','date','select'].includes(field.kind))
 expect(TOPICS.every(key=>fields.filter(field=>field.key===key).length===1)).toBe(true)
 const states={finding:'supports',record_type:'arrangement',resource_state:'reported_available',delivery_state:'reported_delivered',acceptance_state:'reported_accepted',maintenance_state:'reported_completed',control_state:'reported_effective',improvement_state:'reported_result'},answers={}
 for(const field of fields){
  const control=panel.locator('[id$="-'+field.key+'"]');await reveal(control)
  const value=field.key==='title'?'Synthetic operations, not an executable workflow':field.kind==='date'?['ends_on','review_on','maintenance_due_on'].includes(field.key)?'2099-12-31':'2026-09-01':field.kind==='select'?(states[field.key]??'unknown'):({
   work_scope:'Workshop pack assembly',output_unit:'Packs',resource_scope:'One synthetic team',reporting_window:'September2026',demand_units:'120',capacity_units:'100',observed_output_units:'80',observed_work_hours:'20',
   resource_observation:'The owner reported resources; nothing is reserved',delivery_observation:'Eighty packs reportedly delivered; no order executed',acceptance_observation:'Recipient reported acceptance within the stated scope',control_observation:'Owner reported a check; effectiveness not independently verified',document_reference:'Synthetic instructions, not fetched or executed',improvement_observation:'Owner reported less waiting; no causal gain inferred',
  }[field.key]??'Synthetic '+field.key+'; bounded declaration, not approval or execution.')
  answers[field.key]=value
  if(field.kind==='select')await control.selectOption(value);else await control.fill(value)
 }
 const dependencies=panel.getByTestId('operations-dependencies');await reveal(dependencies)
 const dependency=dependencies.getByTestId('operations-dependency-'+relation.id)
 await reveal(dependency.locator('input[type="checkbox"]'));await dependency.getByRole('checkbox').check()
 const sources=panel.getByRole('region',{name:'Sources for this operations record',exact:true});await reveal(sources)
 await sources.getByRole('button',{name:'Load source records',exact:true}).click()
 await sources.getByRole('checkbox',{name:/Synthetic operations observation/}).check()
 const save=async()=>{await form.getByRole('button',{name:'Connect my answers'}).click();await expect(form.getByRole('status')).toContainText('Your answers are saved')}
 await save()
 let stored=component(await catalogue()),item=stored.draft_inputs.operations_register.items[0]
 const firstId=item.id
 for(const [key,value]of Object.entries(legacy))expect(stored.draft_inputs[key]).toEqual(value)
 for(const [key,value]of Object.entries(answers))expect(item[key]).toBe(value)
 expect(item.dependency_relation_ids).toEqual([relation.id])
 const currentReview=()=>catalogue().then(data=>component(data).last_result.discovery_review.items.find(row=>row.id===firstId).operations_review)
 let report=await currentReview()
 for(const key of Object.keys(states).filter(key=>key!=='finding'))expect(report[key]).toBe(states[key])
 for(const flag of FALSE_FLAGS)expect(report[flag]).toBe(false)
 expect(stored.last_result.calculated_metrics).toEqual({})
 expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|source_index_ids/)
 expect(await platformState()).toEqual(platformBefore)

 // A separate partial value stream inherits no observations, rights or sources.
 await panel.getByRole('button',{name:'Add operations record',exact:true}).click()
 const title=panel.locator('[id$="-title"]'),type=panel.locator('[id$="-record_type"]')
 await reveal(title);await title.fill('Independent delivery case');await type.selectOption('delivery_case')
 await save()
 stored=component(await catalogue());const second=stored.draft_inputs.operations_register.items[1],secondId=second.id
 expect(second.control_state).toBe('unknown');expect(second.delivery_state).toBe('unknown');expect(second.evidence_links??[]).toEqual([])
 await page.reload();await chooseBuilderComponent(page,'operations_delivery')
 const selection=panel.locator('#discovery-selection-operations')
 await selection.selectOption(secondId);await expect(title).toHaveValue('Independent delivery case')
 await selection.selectOption(firstId)
 for(const key of TOPICS)expect(component(await catalogue()).draft_inputs.operations_register.items[0][key]).toBe(answers[key])
 let q=report.quantities
 expect(q.planned_shortfall_units).toBe('20');expect(q.planned_load_percent).toBe('120.00');expect(q.observed_output_per_hour).toBe('4.00')
 const acceptance=panel.locator('[id$="-acceptance_state"]');await reveal(acceptance);await acceptance.selectOption('rejected');await save()
 report=await currentReview();expect(report.acceptance_state).toBe('rejected');expect(report.delivery_state).toBe('reported_delivered');expect(report.resource_state).toBe('reported_available')
 const capacity=panel.locator('[id$="-capacity_units"]');await reveal(capacity);await capacity.fill('0');await save()
 report=await currentReview();expect(report.quantities.planning_status).toBe('needs_review');expect(report.quantities.planned_load_percent).toBeNull();expect(report.quantities.planned_shortfall_units).toBe('120')
 const hours=panel.locator('[id$="-observed_work_hours"]');await reveal(hours);await hours.fill('0');await save()
 report=await currentReview();expect(report.quantities.observed_status).toBe('needs_input');expect(report.quantities.observed_output_per_hour).toBeNull()
 await reveal(capacity);await capacity.fill('100');await reveal(hours);await hours.fill('20');await save()
 report=await currentReview();expect(report.quantities.planned_load_percent).toBe('120.00');expect(report.quantities.observed_output_per_hour).toBe('4.00')
 for(const flag of FALSE_FLAGS)expect(report[flag]).toBe(false)

 // A reviewed old basis causes an actual atomic409; the UI retains the proposed edit.
 await reveal(sources);await sources.getByRole('button',{name:'Load source records',exact:true}).click()
 await page.route('**/api/v1/venture-builder/foundations',async route=>{const response=await route.fetch(),data=await response.json();data.evidence_options.find(row=>row.id===source.id).basis='0'.repeat(64);await route.fulfill({response,json:data})})
 await sources.getByRole('button',{name:'Refresh source records',exact:true}).click()
 await sources.getByRole('button',{name:'I reviewed the changed source; use this version',exact:true}).click()
 const beforeConflict=component(await catalogue()),historyBefore=await json(await request.get(API+'/v1/venture-builder/components/operations_delivery/history',{headers}))
 await reveal(title);await title.fill('Unsaved operations design survives source conflict')
 await form.getByRole('button',{name:'Connect my answers'}).click();await expect(form.getByRole('alert')).toBeVisible();await expect(title).toHaveValue('Unsaved operations design survives source conflict')
 const afterConflict=component(await catalogue())
 expect(afterConflict.draft_inputs).toEqual(beforeConflict.draft_inputs);expect(afterConflict.state.version).toBe(beforeConflict.state.version);expect(afterConflict.last_result).toEqual(beforeConflict.last_result)
 expect(await json(await request.get(API+'/v1/venture-builder/components/operations_delivery/history',{headers}))).toEqual(historyBefore)
 await page.unroute('**/api/v1/venture-builder/foundations');await sources.getByRole('button',{name:'Refresh source records',exact:true}).click()
 await sources.getByRole('button',{name:'I reviewed the changed source; use this version',exact:true}).click();await save()

 // Malformed successful dependency refresh preserves choices and disables new selection.
 await reveal(dependencies);await reveal(dependency.locator('input[type="checkbox"]'))
 await page.route('**/api/v1/venture-builder/components',async route=>{const response=await route.fetch(),data=await response.json();schema(data).dependency_options={};await route.fulfill({response,json:data})})
 await dependencies.getByTestId('operations-dependencies-refresh').click();await expect(dependencies.getByRole('alert')).toBeVisible()
 await expect(dependency.getByRole('checkbox')).toBeChecked();await expect(dependency.getByRole('checkbox')).toBeDisabled();await expect(title).toHaveValue('Unsaved operations design survives source conflict')
 await page.unroute('**/api/v1/venture-builder/components');await dependencies.getByTestId('operations-dependencies-refresh').click();await expect(dependencies.getByRole('alert')).toHaveCount(0)
 // A forged execution flag in a successful response never produces a trusted review.
 await page.route('**/api/v1/venture-builder/components/operations_delivery/compose',async route=>{const response=await route.fetch(),data=await response.json();data.discovery_review.items[0].operations_review.delivery_executed=true;await route.fulfill({response,json:data})})
 await save()
 const review=page.getByTestId('operations-review').first();await reveal(review);await expect(review.getByRole('alert')).toContainText('could not be read safely')
 await expect(title).toHaveValue('Unsaved operations design survives source conflict')
 await page.unroute('**/api/v1/venture-builder/components/operations_delivery/compose');await save();await expect(review.getByRole('alert')).toHaveCount(0)
 // A mathematically forged but syntactically valid metric must also fail closed.
 await page.route('**/api/v1/venture-builder/components/operations_delivery/compose',async route=>{const response=await route.fetch(),data=await response.json();data.discovery_review.items[0].operations_review.quantities.planned_load_percent='119.99';await route.fulfill({response,json:data})})
 await save();await expect(review.getByRole('alert')).toContainText('could not be read safely')
 await page.unroute('**/api/v1/venture-builder/components/operations_delivery/compose');await save();await expect(review.getByRole('alert')).toHaveCount(0)
 const metrics=page.getByTestId('operations-metrics-'+firstId).first();await reveal(metrics);await metrics.scrollIntoViewIfNeeded()
 await expect(metrics).toContainText('120.00%');await expect(metrics).toContainText('4.00');await expect(metrics).toContainText('Packs')
 await page.screenshot({path:info.outputPath('operations-metrics-'+width+'.png')})
 const recipient=page.getByTestId('operations-acceptance-'+firstId).first();await reveal(recipient);await recipient.scrollIntoViewIfNeeded();await expect(recipient).toContainText('Reported rejected')
 await page.screenshot({path:info.outputPath('operations-acceptance-'+width+'.png')})
 await page.getByRole('combobox',{name:'Language',exact:true}).selectOption('nl')
 await reveal(title);await title.scrollIntoViewIfNeeded();await expect(panel).toContainText('Operationeel dossier toevoegen')
 await page.screenshot({path:info.outputPath('operations-nl-'+width+'.png')})
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
 await expect(page.locator('vite-error-overlay')).toHaveCount(0)
 expect(errors).toEqual([]);expect(prohibited).toEqual([])
 expect(conflicts.filter(url=>url.endsWith('/operations_delivery/compose'))).toHaveLength(1)
 expect(await platformState()).toEqual(platformBefore)
 for(const flag of FALSE_FLAGS)expect((await currentReview())[flag]).toBe(false)
})
