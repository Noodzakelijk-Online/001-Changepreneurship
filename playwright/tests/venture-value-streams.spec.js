import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.VALUE_STREAMS_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires isolated loopback VALUE_STREAMS_API_BASE')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(API + '/health')).status(), { timeout: 30000 }).toBe(200) })
const TOPICS = ["end_to_end_value_streams","customer_facing_processes","management_processes","support_processes","process_owners","inputs_and_outputs","activities","hand_offs","decision_points","dependencies","business_rules","standard_operating_procedures","exceptions","process_controls","process_documentation","process_metrics","process_automation","process_improvement"]
const FALSE_FLAGS = ['workflow_executed','automation_authorized','control_verified','notification_sent']
const common = { current_state:'Synthetic process definition', desired_state:'Separate intended work from reported outcomes', accountable_owner:'Synthetic founder', key_assumption:'A process document does not execute any work' }
const legacy = { historical_process: { keep:true, zero:0 }, historical_steps:['retain',null,false] }
const component = data => data.components.find(row => row.id === 'value_streams')
const schema = data => component(data).inputs.find(row => row.key === 'value_streams_register')
async function json(response, status=200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function reveal(control) { await expect(control).toBeAttached(); for(const group of await control.locator('xpath=ancestor::details').all()) if(await group.getAttribute('open')===null) await group.locator(':scope > summary').click() }
async function seed(request) {
 const username='process_'+randomUUID().slice(0,10)
 const account=await json(await request.post(API+'/auth/register',{data:{username,password:'Synthetic-'+randomUUID()+'!',email:username+'@example.test'}}),201)
 const headers={Authorization:'Bearer '+account.session_token}
 await json(await request.post(API+'/v1/onboarding/intake',{headers,data:{starting_point:'vague_idea',answers:{q_problem:common.current_state,q_who:'Volunteer coordinators',q_evidence:'customerConversations',q_runway:'sixPlusMonths',q_time:'fifteenPlusHours',q_fear:'Mistaking process plans for executed work',q_regulatory:'no'}}}),201)
 await json(await request.post(API+'/v1/evidence',{headers,data:{evidence_type:'document_upload',strength:'DIRECT',description:'Synthetic process observation',collected_at:'2026-09-01'}}),201)
 const source=(await json(await request.get(API+'/v1/venture-builder/foundations',{headers}))).evidence_options.find(row=>row.description==='Synthetic process observation')
 const catalogue=()=>request.get(API+'/v1/venture-builder/components',{headers}).then(json)
 const before=component(await catalogue())
 await json(await request.put(API+'/v1/venture-builder/components/value_streams',{headers,data:{base_version:before.state.version,inputs:{...common,...legacy}}}))
 const graph=await json(await request.get(API+'/v1/venture-builder/components/value_streams/connections',{headers}))
 const relation={id:randomUUID(),type:'depends_on',target_component_id:'customer_success',rationale:'A process supports a customer outcome without inheriting acceptance or authority',review_on:'2099-12-31',reviewed_basis:graph.targets.find(row=>row.component_id==='customer_success').basis}
 await json(await request.put(API+'/v1/venture-builder/components/value_streams/connections',{headers,data:{base_version:graph.base_version,relations:[relation]}}))
 const platformState=async()=>({
  onboarding:await json(await request.get(API+'/v1/onboarding/snapshot',{headers})),
  notifications:await json(await request.get(API+'/v1/notifications',{headers})),
  reminders:await json(await request.get(API+'/v1/notifications/reminders',{headers})),
 })
 return {token:account.session_token,headers,catalogue,source,relation,platformState}
}
for(const width of [390,1440]) test('value streams preserves process reports without executing work at '+width+'px',async({page,request},info)=>{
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
 await chooseBuilderComponent(page,'value_streams')
 const form=page.getByTestId('analysis-form'),panel=page.getByTestId('value_streams-register')
 await expect(panel).toBeVisible()
 await panel.getByRole('button',{name:'Add process record',exact:true}).click()
 await expect(panel.getByTestId('value-streams-scope_and_ownership-details')).not.toHaveAttribute('open','')
 await expect(panel.locator('[id$="-process_category"]')).toBeHidden()
 await panel.scrollIntoViewIfNeeded();await page.screenshot({path:info.outputPath('process-start-'+width+'.png')})
 const fields=schema(await catalogue()).sections.flatMap(section=>section.fields).filter(field=>['text','date','select'].includes(field.kind))
 expect(TOPICS.every(key=>fields.filter(field=>field.key===key).length===1)).toBe(true)
 const states={finding:'supports',record_type:'process',process_category:'customer_facing',document_state:'reported_in_use',automation_state:'reported_automated',control_state:'reported_effective',exception_state:'observed',improvement_state:'reported_result'},answers={}
 for(const field of fields){
  const control=panel.locator('[id$="-'+field.key+'"]');await reveal(control)
  const value=field.key==='title'?'Synthetic process, not an executable workflow':field.kind==='date'?['ends_on','review_on'].includes(field.key)?'2099-12-31':'2026-09-01':field.kind==='select'?(states[field.key]??'unknown'):({
   input_description:'A scoped request for a workshop place',input_origin:'Workshop coordinator',output_description:'A documented workshop plan',output_recipient:'Workshop facilitator',handoff_sender:'Intake coordinator',handoff_receiver:'Workshop facilitator',
   handoff_observation:'One handoff was reported by the facilitator; no task was executed here',control_observation:'Owner reported a check; effectiveness is not verified by the platform',automation_system:'Described external scheduling system, not connected',business_rules:'If a place is available, a person reviews the request; this is not executable code',document_reference:'Synthetic procedure reference, not fetched',improvement_result:'Owner reported shorter waiting; no measured saving or causal effect inferred',
  }[field.key]??'Synthetic '+field.key+'; bounded declaration, not approval or execution.')
  answers[field.key]=value
  if(field.kind==='select')await control.selectOption(value);else await control.fill(value)
 }
 const dependencies=panel.getByTestId('value_streams-dependencies');await reveal(dependencies)
 const dependency=dependencies.getByTestId('value_streams-dependency-'+relation.id)
 await reveal(dependency.locator('input[type="checkbox"]'));await dependency.getByRole('checkbox').check()
 const sources=panel.getByRole('region',{name:'Sources for this process record',exact:true});await reveal(sources)
 await sources.getByRole('button',{name:'Load source records',exact:true}).click()
 await sources.getByRole('checkbox',{name:/Synthetic process observation/}).check()
 const save=async()=>{await form.getByRole('button',{name:'Connect my answers'}).click();await expect(form.getByRole('status')).toContainText('Your answers are saved')}
 await save()
 let stored=component(await catalogue()),item=stored.draft_inputs.value_streams_register.items[0]
 const firstId=item.id
 for(const [key,value]of Object.entries(legacy))expect(stored.draft_inputs[key]).toEqual(value)
 for(const [key,value]of Object.entries(answers))expect(item[key]).toBe(value)
 expect(item.dependency_relation_ids).toEqual([relation.id])
 const currentReview=()=>catalogue().then(data=>component(data).last_result.discovery_review.items.find(row=>row.id===firstId).value_streams_review)
 let report=await currentReview()
 for(const key of Object.keys(states).filter(key=>key!=='finding'))expect(report[key]).toBe(states[key])
 for(const flag of FALSE_FLAGS)expect(report[flag]).toBe(false)
 expect(stored.last_result.calculated_metrics).toEqual({})
 expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|source_index_ids/)
 expect(await platformState()).toEqual(platformBefore)

 // A separate partial value stream inherits no observations, rights or sources.
 await panel.getByRole('button',{name:'Add process record',exact:true}).click()
 const title=panel.locator('[id$="-title"]'),type=panel.locator('[id$="-record_type"]')
 await reveal(title);await title.fill('Independent planned value stream');await type.selectOption('value_stream')
 await save()
 stored=component(await catalogue());const second=stored.draft_inputs.value_streams_register.items[1],secondId=second.id
 expect(second.control_state).toBe('unknown');expect(second.automation_state).toBe('unknown');expect(second.evidence_links??[]).toEqual([])
 await page.reload();await chooseBuilderComponent(page,'value_streams')
 const selection=panel.locator('#discovery-selection-value_streams')
 await selection.selectOption(secondId);await expect(title).toHaveValue('Independent planned value stream')
 await selection.selectOption(firstId)
 for(const key of TOPICS)expect(component(await catalogue()).draft_inputs.value_streams_register.items[0][key]).toBe(answers[key])
 const documentState=panel.locator('[id$="-document_state"]');await reveal(documentState);await documentState.selectOption('retired');await save()
 report=await currentReview();expect(report.document_state).toBe('retired');expect(report.control_state).toBe('reported_effective');expect(report.automation_state).toBe('reported_automated')
 const ends=panel.locator('[id$="-ends_on"]');await reveal(ends);await ends.fill('2026-09-01');await save()
 report=await currentReview();expect(report.effective_period_ended).toBe(true);expect(report.document_state).toBe('retired');for(const flag of FALSE_FLAGS)expect(report[flag]).toBe(false)

 // A reviewed old basis causes an actual atomic409; the UI retains the proposed edit.
 await reveal(sources);await sources.getByRole('button',{name:'Load source records',exact:true}).click()
 await page.route('**/api/v1/venture-builder/foundations',async route=>{const response=await route.fetch(),data=await response.json();data.evidence_options.find(row=>row.id===source.id).basis='0'.repeat(64);await route.fulfill({response,json:data})})
 await sources.getByRole('button',{name:'Refresh source records',exact:true}).click()
 await sources.getByRole('button',{name:'I reviewed the changed source; use this version',exact:true}).click()
 const beforeConflict=component(await catalogue()),historyBefore=await json(await request.get(API+'/v1/venture-builder/components/value_streams/history',{headers}))
 await reveal(title);await title.fill('Unsaved process design survives source conflict')
 await form.getByRole('button',{name:'Connect my answers'}).click();await expect(form.getByRole('alert')).toBeVisible();await expect(title).toHaveValue('Unsaved process design survives source conflict')
 const afterConflict=component(await catalogue())
 expect(afterConflict.draft_inputs).toEqual(beforeConflict.draft_inputs);expect(afterConflict.state.version).toBe(beforeConflict.state.version);expect(afterConflict.last_result).toEqual(beforeConflict.last_result)
 expect(await json(await request.get(API+'/v1/venture-builder/components/value_streams/history',{headers}))).toEqual(historyBefore)
 await page.unroute('**/api/v1/venture-builder/foundations');await sources.getByRole('button',{name:'Refresh source records',exact:true}).click()
 await sources.getByRole('button',{name:'I reviewed the changed source; use this version',exact:true}).click();await save()

 // Malformed successful dependency refresh preserves choices and disables new selection.
 await reveal(dependencies);await reveal(dependency.locator('input[type="checkbox"]'))
 await page.route('**/api/v1/venture-builder/components',async route=>{const response=await route.fetch(),data=await response.json();schema(data).dependency_options={};await route.fulfill({response,json:data})})
 await dependencies.getByTestId('value_streams-dependencies-refresh').click();await expect(dependencies.getByRole('alert')).toBeVisible()
 await expect(dependency.getByRole('checkbox')).toBeChecked();await expect(dependency.getByRole('checkbox')).toBeDisabled();await expect(title).toHaveValue('Unsaved process design survives source conflict')
 await page.unroute('**/api/v1/venture-builder/components');await dependencies.getByTestId('value_streams-dependencies-refresh').click();await expect(dependencies.getByRole('alert')).toHaveCount(0)
 // A forged execution flag in a successful response never produces a trusted review.
 await page.route('**/api/v1/venture-builder/components/value_streams/compose',async route=>{const response=await route.fetch(),data=await response.json();data.discovery_review.items[0].value_streams_review.workflow_executed=true;await route.fulfill({response,json:data})})
 await save()
 const review=page.getByTestId('value-streams-review').first();await reveal(review);await expect(review.getByRole('alert')).toContainText('could not be read safely')
 await expect(title).toHaveValue('Unsaved process design survives source conflict')
 await page.unroute('**/api/v1/venture-builder/components/value_streams/compose');await save();await expect(review.getByRole('alert')).toHaveCount(0)
 const document=page.getByTestId('value-streams-document-'+firstId).first();await reveal(document);await document.scrollIntoViewIfNeeded();await expect(document).toContainText(answers.version_label)
 await page.screenshot({path:info.outputPath('process-document-'+width+'.png')})
 const automation=page.getByTestId('value-streams-automation-'+firstId).first();await reveal(automation);await automation.scrollIntoViewIfNeeded();await expect(automation).toContainText(answers.automation_system)
 await page.screenshot({path:info.outputPath('process-automation-'+width+'.png')})
 await page.getByRole('combobox',{name:'Language',exact:true}).selectOption('nl')
 await reveal(title);await title.scrollIntoViewIfNeeded();await expect(panel).toContainText('Procesdossier toevoegen')
 await page.screenshot({path:info.outputPath('process-nl-'+width+'.png')})
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
 await expect(page.locator('vite-error-overlay')).toHaveCount(0)
 expect(errors).toEqual([]);expect(prohibited).toEqual([])
 expect(conflicts.filter(url=>url.endsWith('/value_streams/compose'))).toHaveLength(1)
 expect(await platformState()).toEqual(platformBefore)
 for(const flag of FALSE_FLAGS)expect((await currentReview())[flag]).toBe(false)
})
