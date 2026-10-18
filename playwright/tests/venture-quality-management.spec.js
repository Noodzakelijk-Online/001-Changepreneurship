import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.QUALITY_MANAGEMENT_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires an isolated loopback QUALITY_MANAGEMENT_API_BASE')
test.use({ storageState: { cookies: [], origins: [] } })
const TOPICS = ['quality_policy','quality_objectives','customer_requirements','product_service_standards','acceptance_criteria','quality_assurance','quality_control','testing','verification','validation','defect_management','corrective_action','preventive_action','root_cause_analysis','quality_audits','supplier_quality','customer_complaints','continuous_improvement','quality_records','management_review']
const common = { current_state:'Synthetic local venture', desired_state:'Consistent repair service', accountable_owner:'Synthetic founder', key_assumption:'A saved quality report must not certify or release a product' }
const component = data => data.components.find(row => row.id === 'quality_management')
const schema = data => component(data).inputs.find(row => row.key === 'quality_management_register')
async function json(response, status=200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function reveal(control) { for (const group of await control.locator('xpath=ancestor::details').all()) if (await group.getAttribute('open') === null) await group.locator(':scope > summary').click() }

test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(API + '/health')).status(), { timeout:30000 }).toBe(200) })

for (const width of [390,1440]) test(`quality draft saves, reloads and keeps evidence scoped at ${width}px`, async ({ page, request }, info) => {
  const username = `quality_${randomUUID().slice(0,10)}`
  const account = await json(await request.post(API + '/auth/register', { data:{ username, password:`Synthetic-${randomUUID()}!`, email:`${username}@example.test` } }),201)
  const headers = { Authorization:`Bearer ${account.session_token}` }
  await json(await request.post(API + '/v1/onboarding/intake', { headers, data:{ starting_point:'vague_idea', answers:{ q_problem:common.current_state, q_who:'Local workshop owners', q_evidence:'customerConversations', q_runway:'sixPlusMonths', q_time:'fifteenPlusHours', q_fear:'Treating reports as proof', q_regulatory:'no' } } }),201)
  await json(await request.post(API + '/v1/evidence', { headers, data:{ evidence_type:'document_upload', strength:'DIRECT', description:'Synthetic scoped quality check record', collected_at:'2026-09-20' } }),201)
  const catalogue = async () => json(await request.get(API + '/v1/venture-builder/components', { headers }))
  const before = await catalogue(), state = component(before)
  await json(await request.put(API + '/v1/venture-builder/components/quality_management', { headers, data:{ base_version:state.state.version, inputs:{...common} } }))
  const errors=[], blocked=[]
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/*', route => {
    const url = new URL(route.request().url()), allowed = new Set(['127.0.0.1','localhost',new URL(API).hostname])
    if ((url.protocol.startsWith('http') && !allowed.has(url.hostname)) || /checkout|refund|\/execute|\/publish|\/api\/ai\/|\/privacy\/(?:export|delete-account)/.test(url.pathname)) { blocked.push(url.pathname); return route.abort() }
    return route.continue()
  })
  await page.addInitScript(token => { sessionStorage.setItem('changepreneurship_session_token',token); localStorage.setItem('cp_locale','en') }, account.session_token)
  await page.setViewportSize({width,height:1000}); await page.goto('/venture-builder')
  await expect(page).toHaveTitle(/Changepreneurship/); await chooseBuilderComponent(page,'quality_management')
  const form=page.getByTestId('analysis-form'), panel=page.getByTestId('quality_management-register')
  await expect(panel).toBeVisible(); await panel.getByRole('button',{name:'Add quality record',exact:true}).click()
  await expect(panel).toContainText('Prepare the work')
  const connections=panel.getByTestId('quality_management-dependencies')
  await expect(connections).toContainText('Existing connections for this quality record')
  await expect(connections).not.toContainText(/could not be loaded safely/i)
  const fields=schema(await catalogue()).sections.flatMap(section=>section.fields)
  expect(TOPICS.filter(key=>fields.filter(field=>field.key===key).length!==1).map(key=>[key,fields.filter(field=>field.key===key).length])).toEqual([])
  const answers={ title:'Synthetic release checks', quality_scope:'Release process', accountable_owner:'Synthetic founder', customer_requirement:'Readable repair instruction', quality_assurance:'Review the instruction before sending', assurance_state:'reported_effective', process_controls:'A second person checks the instruction', assurance_observation:'Founder reports that the second-person check occurred.', assurance_on:'2026-09-20', review_on:'2099-12-31' }
  for (const [key,value] of Object.entries(answers)) { const control=panel.locator(`[id$="-${key}"]`); await reveal(control); const field=fields.find(item=>item.key===key); if(field.kind==='select')await control.selectOption(value);else await control.fill(value) }
  const scoped=panel.getByTestId('quality_management-assurance-sources')
  await reveal(scoped); if(await scoped.getAttribute('open')===null)await scoped.locator(':scope > summary').click()
  await scoped.getByRole('button',{name:'Load source records'}).click()
  await scoped.getByRole('checkbox',{name:/Synthetic scoped quality check record/}).check()
  await page.screenshot({path:info.outputPath('quality-management-draft-'+width+'.png')})
  await form.getByRole('button',{name:'Connect my answers'}).click(); await expect(form.getByRole('status')).toContainText('Your answers are saved')
  let saved=component(await catalogue()), item=saved.draft_inputs.quality_management_register.items[0], id=item.id
  expect(item.assurance_evidence_links).toHaveLength(1)
  for(const key of ['direction_evidence_links','control_evidence_links','improvement_evidence_links','oversight_evidence_links'])expect(item[key]).toEqual([])
  let row=saved.last_result.discovery_review.items.find(candidate=>candidate.id===id)
  expect(row.quality_management_review.areas.assurance.source_review.evidence_status).toBe('current')
  expect(row.quality_management_review.areas.control).toBeUndefined()
  const summary=page.getByTestId('quality-management-review')
  await expect(summary).toContainText('Quality summary')
  await expect(summary).toContainText('Available and current')
  const qualityDetails=summary.locator('details').first()
  await qualityDetails.locator(':scope > summary').click()
  await expect(qualityDetails).toContainText('Available and current')
  await summary.screenshot({path:info.outputPath('quality-management-summary-'+width+'.png')})
  for(const key of ['quality_management_system_certified','requirements_confirmed','approval_or_release_authorized'])expect(row.quality_management_review[key]).toBe(false)
  await page.reload(); await page.goto('/venture-builder'); await chooseBuilderComponent(page,'quality_management')
  await expect(panel.locator('[id$="-quality_scope"]')).toHaveValue('Release process')
  await page.getByRole('combobox',{name:'Language',exact:true}).selectOption('nl')
  await expect(panel).toContainText('Kwaliteit en consistentie')
  await expect(page.getByTestId('quality-management-review')).toContainText('Kwaliteit in beeld')
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0); expect(errors).toEqual([]); expect(blocked).toEqual([])
})
