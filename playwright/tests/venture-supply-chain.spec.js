import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.SUPPLY_CHAIN_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires an isolated loopback SUPPLY_CHAIN_API_BASE')
test.use({ storageState: { cookies: [], origins: [] } })
const TOPICS = ['sourcing_strategy','supplier_selection','procurement','purchasing','supplier_contracts','partner_contracts','vendor_onboarding','supplier_performance','materials','inventory','warehousing','transportation','distribution','reverse_logistics','ethical_sourcing','supplier_concentration','third_party_risk','partner_dependencies','service_providers','outsourcing','partner_onboarding_and_offboarding','supply_chain_resilience']
const common = { current_state:'Synthetic local venture', desired_state:'Reliable partner delivery', accountable_owner:'Synthetic founder', key_assumption:'A saved partner report must not execute a purchase or grant access' }
const component = data => data.components.find(row => row.id === 'supply_chain')
const schema = data => component(data).inputs.find(row => row.key === 'supply_chain_register')
async function json(response, status=200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function reveal(control) {
  for (const group of await control.locator('xpath=ancestor::details').all())
    if (await group.getAttribute('open') === null) await group.locator(':scope > summary').click()
}

test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(API + '/health')).status(), { timeout: 30000 }).toBe(200) })

for (const width of [390, 1440]) test(`supply-chain partner draft saves, reloads and keeps sources scoped at ${width}px`, async ({ page, request }, info) => {
  const username = `supply_${randomUUID().slice(0,10)}`
  const account = await json(await request.post(API + '/auth/register', { data: { username, password: `Synthetic-${randomUUID()}!`, email: `${username}@example.test` } }), 201)
  const headers = { Authorization: `Bearer ${account.session_token}` }
  await json(await request.post(API + '/v1/onboarding/intake', { headers, data: { starting_point:'vague_idea', answers:{ q_problem:common.current_state, q_who:'Local workshop owners', q_evidence:'customerConversations', q_runway:'sixPlusMonths', q_time:'fifteenPlusHours', q_fear:'Assuming delivery or permission', q_regulatory:'no' } } }), 201)
  await json(await request.post(API + '/v1/evidence', { headers, data: { evidence_type:'document_upload', strength:'DIRECT', description:'Synthetic terms record for scoped review', collected_at:new Date().toISOString().slice(0,10) } }), 201)
  const source = (await json(await request.get(API + '/v1/venture-builder/foundations', { headers }))).evidence_options.find(row => row.description === 'Synthetic terms record for scoped review')
  const catalogue = async () => json(await request.get(API + '/v1/venture-builder/components', { headers }))
  const before = await catalogue(), state = component(before)
  await json(await request.put(API + '/v1/venture-builder/components/supply_chain', { headers, data:{ base_version:state.state.version, inputs:{ ...common } } }))

  const errors=[], blocked=[]
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/*', route => {
    const request = route.request(), url = new URL(request.url())
    const allowedHosts = new Set(['127.0.0.1','localhost',new URL(API).hostname])
    const prohibited = /checkout|refund|\/execute|\/publish|\/api\/ai\/|\/privacy\/(?:export|delete-account)|\/onboarding\/export/.test(url.pathname)
    if ((url.protocol.startsWith('http') && !allowedHosts.has(url.hostname)) || prohibited) { blocked.push(request.method()+' '+url.pathname); return route.abort() }
    return route.continue()
  })
  await page.addInitScript(token => { sessionStorage.setItem('changepreneurship_session_token',token); localStorage.setItem('cp_locale','en') }, account.session_token)
  await page.setViewportSize({ width, height:1000 })
  await page.goto('/venture-builder')
  await expect(page).toHaveTitle(/Changepreneurship/)
  await chooseBuilderComponent(page,'supply_chain')
  const form=page.getByTestId('analysis-form'), panel=page.getByTestId('supply_chain-register')
  await expect(panel).toBeVisible()
  await panel.getByRole('button',{name:'Add partner record',exact:true}).click()
  const allFields=schema(await catalogue()).sections.flatMap(section=>section.fields)
  expect(TOPICS.every(key=>allFields.filter(field=>field.key===key).length===1)).toBe(true)
  for (const [key,value] of Object.entries({ title:'Synthetic partner relationship', record_type:'partner_relationship', accountable_party:'Synthetic founder', counterparty:'Synthetic repair supplier', work_scope:'Parts supply', intended_output:'Repair parts', recipient:'Workshop', terms_reference:'Synthetic source only', review_on:'2099-12-31' })) {
    const control=panel.locator(`[id$="-${key}"]`); await reveal(control)
    const field=allFields.find(item=>item.key===key)
    if(field.kind==='select')await control.selectOption(value);else await control.fill(value)
  }
  const scoped=panel.getByTestId('supply-chain-contract-sources')
  if(await scoped.getAttribute('open')===null)await scoped.locator(':scope > summary').click()
  await reveal(scoped)
  await scoped.getByRole('button',{name:'Load source records'}).click()
  await scoped.getByRole('checkbox',{name:/Synthetic terms record for scoped review/}).check()
  await page.screenshot({path:info.outputPath('supply-chain-draft-'+width+'.png')})
  await form.getByRole('button',{name:'Connect my answers'}).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  let saved=component(await catalogue()), item=saved.draft_inputs.supply_chain_register.items[0], id=item.id
  expect(item.contract_evidence_links).toHaveLength(1)
  for(const field of ['selection_evidence_links','delivery_evidence_links','acceptance_evidence_links','ethical_evidence_links','risk_evidence_links'])expect(item[field]).toEqual([])
  let row=saved.last_result.discovery_review.items.find(candidate=>candidate.id===id)
  expect(row.supply_chain_review.areas.contract.evidence_status).toBe('current')
  expect(row.supply_chain_review.areas.selection.evidence_status).toBe('unlinked')
  for(const flag of ['purchase_executed','payment_executed','inventory_updated','account_access_changed','credentials_revoked','certification_granted','launch_authorized'])expect(row.supply_chain_review[flag]).toBe(false)
  await page.reload();await chooseBuilderComponent(page,'supply_chain')
  await expect(panel.locator('[id$="-counterparty"]')).toHaveValue('Synthetic repair supplier')
  const topics=schema(await catalogue()).sections.flatMap(section=>section.fields).filter(field=>TOPICS.includes(field.key))
  expect(topics).toHaveLength(22)
  await page.getByRole('combobox',{name:'Language',exact:true}).selectOption('nl')
  await expect(panel).toContainText('Toeleveringsketen, inkoop en partnerlevering')
  await expect(panel.locator('[id$="-counterparty"]')).toHaveValue('Synthetic repair supplier')
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(errors).toEqual([]);expect(blocked).toEqual([])
})
