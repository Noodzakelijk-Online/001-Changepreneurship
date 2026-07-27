// Debug script: check if PhaseGate renders for market-research URL
const { chromium } = require('playwright');
const fs = require('fs');

(async () => {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext();

  const draftToken = fs.existsSync('/tmp/playwright-draft-token.txt')
    ? fs.readFileSync('/tmp/playwright-draft-token.txt', 'utf-8').trim()
    : null;

  if (!draftToken) {
    console.log('NO DRAFT TOKEN — globalSetup must run first');
    await browser.close();
    return;
  }

  const page = await context.newPage();
  page.on('console', msg => {
    if (msg.type() !== 'debug') {
      console.log(`[console.${msg.type()}] ${msg.text()}`);
    }
  });
  page.on('pageerror', err => console.log(`[pageerror] ${err.message}`));

  // Inject draft token before app loads
  await page.addInitScript(t => {
    sessionStorage.setItem('changepreneurship_session_token', t);
  }, draftToken);

  console.log('Navigating to /assessment/market-research ...');
  await page.goto(`${process.env.BASE_URL || 'http://127.0.0.1:3000'}/assessment/market-research`);
  await page.waitForTimeout(5000);

  const bodyText = await page.evaluate(() => document.body.innerText.substring(0, 1200));
  console.log('=== PAGE TEXT (first 1200 chars) ===');
  console.log(bodyText);
  console.log('=== END PAGE TEXT ===');

  // Check if specific elements exist
  const hasLocked = await page.locator('text=/Locked|not yet accessible/i').count();
  const hasMarketForm = await page.locator('text=/Market Research|Evidence for Market/i').count();
  const hasPhasePicker = await page.locator('text=/Choose Your Stage|7-Stage Framework/i').count();
  console.log('Has "Locked" text:', hasLocked);
  console.log('Has market research form text:', hasMarketForm);
  console.log('Has phase picker text:', hasPhasePicker);

  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
