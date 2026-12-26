/* Optional browser smoke test; requires Node.js + Playwright and Chromium.
 * 1. UI_FIXTURES_DIR=/path/to/fixtures python frontend_checks/check_final_contract.py
 * 2. UI_FIXTURES_DIR=/path/to/fixtures UI_SCREENSHOTS_DIR=/path/to/output node frontend_checks/check_browser.cjs
 * If using a system Chromium, set CHROMIUM_PATH to its executable.
 * The browser serves local HTML fixtures and the actual static assets only; no backend/DB calls.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const root = path.resolve(__dirname, '..');
const fixtureDir = process.env.UI_FIXTURES_DIR;
if (!fixtureDir) throw Error('Set UI_FIXTURES_DIR to generated test fixture HTML directory.');
const out = process.env.UI_SCREENSHOTS_DIR;
if (out) fs.mkdirSync(out, {recursive: true});
(async () => {
  const browser = await chromium.launch({
    headless: true,
    ...(process.env.CHROMIUM_PATH ? {executablePath: process.env.CHROMIUM_PATH} : {}),
    args: ['--no-sandbox']
  });
  try {
    const page = await browser.newPage({viewport: {width: 1440, height: 1000}});
    const unexpectedErrors = [];
    page.on('pageerror', err => unexpectedErrors.push(err.message));
    await page.route('http://frontend-fixture.test/**', async route => {
      const url = new URL(route.request().url());
      const resource = url.pathname;
      if (resource === '/static/ui/css/main.css' || resource === '/static/ui/js/ui.js') {
        return route.fulfill({path: path.join(root, resource),
          contentType: resource.endsWith('.css') ? 'text/css' : 'application/javascript'});
      }
      if (['/reports.html', '/event_form_error.html', '/event_detail.html'].includes(resource)) {
        return route.fulfill({path: path.join(fixtureDir, resource), contentType: 'text/html'});
      }
      return route.fulfill({status: 404, body: 'Fixture only'});
    });
    const open = async name => page.goto('http://frontend-fixture.test/' + name + '.html');
    const capture = async name => {
      if (out) await page.screenshot({path: path.join(out, 'fixture_' + name + '.png'), fullPage: true});
    };

    await open('reports');
    assert.equal(await page.locator('table').count(), 5);
    for (const value of ['66.67%', 'N/A', '0.00%']) assert(await page.getByText(value, {exact: true}).isVisible());
    await capture('reports');
    await open('event_detail');
    assert(await page.getByText('Event is full.', {exact: true}).isVisible());
    assert(await page.getByText('Lab B-204', {exact: true}).isVisible());
    assert.equal(await page.getByRole('link', {name: 'workshop', exact: true}).getAttribute('href'), '/events/?tag=workshop');
    await capture('event_detail_full');
    await open('event_form_error');
    assert(await page.getByText('Capacity cannot be lower than confirmed registrations.', {exact: true}).isVisible());
    await page.locator('form[data-validate] button[type=submit]').click();
    assert(await page.getByText('Capacity must be at least 3.', {exact: true}).isVisible());
    assert.equal(await page.locator('#capacity').getAttribute('aria-invalid'), 'true');
    await capture('capacity_error');
    await page.locator('#capacity').fill('10');
    // Same-tick simulated submit: second event must be prevented before disabled timer.
    const result = await page.evaluate(async () => {
      const form = document.querySelector('form[data-once][data-validate]');
      const button = form.querySelector('button[type=submit]');
      let disabledOriginal = document.createElement('button');
      disabledOriginal.type = 'submit';
      disabledOriginal.disabled = true;
      form.append(disabledOriginal);
      const first = new SubmitEvent('submit', {cancelable: true, bubbles: true, submitter: button});
      const second = new SubmitEvent('submit', {cancelable: true, bubbles: true, submitter: button});
      const firstAllowed = form.dispatchEvent(first);
      const secondAllowed = form.dispatchEvent(second);
      await new Promise(resolve => setTimeout(resolve, 10));
      const disabled = button.disabled;
      window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}));
      const restored = !button.disabled && disabledOriginal.disabled;
      return {firstAllowed, secondAllowed, disabled, restored};
    });
    assert.deepEqual(result, {firstAllowed: true, secondAllowed: false, disabled: true, restored: true});
    assert.deepEqual(unexpectedErrors, []);
    console.log('OK: five reports, event details, DB message rendering, capacity validation, double-submit and history restore (browser fixtures).');
  } finally {
    await browser.close();
  }
})().catch(err => { console.error(err); process.exitCode = 1; });
