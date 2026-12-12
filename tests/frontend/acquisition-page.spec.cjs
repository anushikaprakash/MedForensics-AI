const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {chromium} = require(path.join(process.env.USERPROFILE, '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));

const root = path.resolve(__dirname, '..', '..');
const output = path.join(root, 'docs', 'acquisition-page-verification');
const qaRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'medforensics-acquisition-'));
const port = '5079';
const base = `http://127.0.0.1:${port}`;
const python = path.join(root, '.venv', 'Scripts', 'python.exe');
const server = spawn(python, [path.join(__dirname, 'acquisition_fixture_server.py')], {
  cwd: root,
  env: {...process.env, MF_ACQ_QA_ROOT: qaRoot, MF_ACQ_QA_PORT: port},
  stdio: ['ignore', 'pipe', 'pipe'],
  windowsHide: true,
});
let serverOutput = '';
server.stdout.on('data', chunk => { serverOutput += chunk.toString(); });
server.stderr.on('data', chunk => { serverOutput += chunk.toString(); });

const waitForServer = async () => {
  for (let attempt = 0; attempt < 80; attempt += 1) {
    try {
      const response = await fetch(`${base}/login`);
      if (response.ok) return;
    } catch {}
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  throw new Error(`Acquisition QA server did not become ready.\n${serverOutput}`);
};

const stopServer = () => {
  if (!server.killed) server.kill();
};

(async () => {
  fs.mkdirSync(output, {recursive: true});
  const consoleErrors = [];
  const requestFailures = [];
  const httpErrors = [];
  let browser;
  try {
    await waitForServer();
    browser = await chromium.launch({headless: true, channel: 'msedge'});
    const context = await browser.newContext({viewport: {width: 1536, height: 960}});
    const page = await context.newPage();
    page.on('pageerror', error => consoleErrors.push(error.message));
    page.on('console', message => {
      if (message.type() === 'error') consoleErrors.push({text: message.text(), location: message.location()});
    });
    page.on('requestfailed', request => requestFailures.push(`${request.method()} ${request.url()} ${request.failure()?.errorText || ''}`));
    page.on('response', response => {
      if (response.status() >= 400) httpErrors.push({status: response.status(), url: response.url()});
    });

    await page.goto(`${base}/login`);
    await page.locator('[name=username]').fill('acquisition-qa');
    await page.locator('[name=password]').fill('Acquisition QA 47! Fixture');
    await Promise.all([
      page.waitForURL(url => !url.pathname.includes('/login')),
      page.locator('[type=submit]').click(),
    ]);
    await page.goto(`${base}/forensic-tools/acquisition`, {waitUntil: 'networkidle'});

    assert.equal(await page.locator('.acquisition-section').count(), 5);
    assert.deepEqual(await page.locator('.acquisition-section h2').allTextContents(), [
      'Investigation', 'Authorized Source', 'Acquisition Information',
      'Authorization and Notes', 'Actions and Results',
    ]);

    const investigations = await page.locator('[name=case_id] option').allTextContents();
    assert.equal(investigations.length, 2);
    assert.ok(investigations.every(value => value.startsWith('MF-QA-')));
    await page.locator('[name=case_id]').selectOption({index: 1});
    assert.equal((await page.locator('[data-investigation-context]').textContent()).trim(), investigations[1].trim());

    const fixture = path.join(root, 'sample_data', 'phase3_forensic_tools', 'synthetic_disk.img');
    await page.locator('[name=source_file]').setInputFiles(fixture);
    assert.equal((await page.locator('[data-selected-file]').textContent()).trim(), path.basename(fixture));
    assert.deepEqual(await page.locator('[name=source_type] option').allTextContents(), [
      'Authorized source file / existing image', 'Logical evidence acquisition',
    ]);
    assert.deepEqual(await page.locator('[name=evidence_type] option').allTextContents(), [
      'Disk / logical forensic image',
      'Memory image (only for a genuine supplied memory dump)',
      'General logical file acquisition',
    ]);
    assert.deepEqual(await page.locator('[name=image_format] option').allTextContents(), ['RAW / DD (byte-for-byte)']);
    await page.locator('[name=notes]').fill('Synthetic browser verification note');
    assert.equal(await page.locator('[name=notes]').inputValue(), 'Synthetic browser verification note');

    const geometry = await page.evaluate(() => {
      const rect = element => {
        const r = element.getBoundingClientRect();
        return {left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height};
      };
      const visibleFields = [...document.querySelectorAll('.acquisition-field')];
      const overlaps = [];
      const childGaps = [];
      for (const field of visibleFields) {
        const children = [...field.children].filter(child => child.getClientRects().length);
        for (let index = 1; index < children.length; index += 1) {
          const previous = rect(children[index - 1]);
          const current = rect(children[index]);
          childGaps.push(current.top - previous.bottom);
          if (current.top < previous.bottom - 0.5) overlaps.push({field: field.textContent.trim().slice(0, 60), previous, current});
        }
      }
      const info = [...document.querySelectorAll('.acquisition-information-grid article')].map(rect);
      const controls = [...document.querySelectorAll('.acquisition-field input:not([type=checkbox]), .acquisition-field select')].map(rect);
      const dock = rect(document.querySelector('.mono-dock'));
      const actions = rect(document.querySelector('.acquisition-actions'));
      return {
        pageWidth: document.documentElement.scrollWidth,
        viewportWidth: innerWidth,
        overlaps,
        info,
        controls,
        minChildGap: Math.min(...childGaps),
        fieldGap: parseFloat(getComputedStyle(document.querySelector('.acquisition-fields')).rowGap),
        sectionMargin: parseFloat(getComputedStyle(document.querySelectorAll('.acquisition-section')[1]).marginTop),
        sectionPadding: parseFloat(getComputedStyle(document.querySelectorAll('.acquisition-section')[1]).paddingTop),
        typography: {
          pageHeading: parseFloat(getComputedStyle(document.querySelector('.acquisition-header h1')).fontSize),
          sectionHeading: parseFloat(getComputedStyle(document.querySelector('.acquisition-section h2')).fontSize),
          label: parseFloat(getComputedStyle(document.querySelector('.acquisition-field > label')).fontSize),
          helper: parseFloat(getComputedStyle(document.querySelector('.field-help')).fontSize),
          button: parseFloat(getComputedStyle(document.querySelector('.acquisition-actions .button')).fontSize),
        },
        headingsVisible: [...document.querySelectorAll('.acquisition-section h2')].every(element => element.getClientRects().length > 0),
        actionsAboveDockAtCurrentScroll: actions.bottom <= dock.top,
      };
    });
    assert.equal(geometry.pageWidth, geometry.viewportWidth);
    assert.deepEqual(geometry.overlaps, []);
    assert.ok(geometry.minChildGap >= 7.5);
    assert.equal(geometry.fieldGap, 20);
    assert.equal(geometry.sectionMargin, 24);
    assert.equal(geometry.sectionPadding, 24);
    assert.deepEqual(geometry.typography, {pageHeading: 52, sectionHeading: 24, label: 16, helper: 14, button: 16});
    assert.ok(geometry.headingsVisible);
    assert.ok(geometry.info.every(item => Math.abs(item.width - geometry.info[0].width) < 1 && Math.abs(item.height - geometry.info[0].height) < 1));
    assert.ok(geometry.controls.every(item => item.height >= 51));

    await page.setViewportSize({width: 1536, height: 2600});
    await page.evaluate(() => {
      document.scrollingElement.scrollTop = 0;
      document.querySelector('main').scrollTop = 0;
    });
    await page.screenshot({path: path.join(output, 'forensic-acquisition-complete.png'), fullPage: true});
    await page.setViewportSize({width: 1536, height: 960});
    await page.locator('.acquisition-actions-section').scrollIntoViewIfNeeded();
    const lower = await page.evaluate(() => {
      const dock = document.querySelector('.mono-dock').getBoundingClientRect();
      const actions = document.querySelector('.acquisition-actions').getBoundingClientRect();
      return {dockTop: dock.top, actionsBottom: actions.bottom, scrollY};
    });
    assert.ok(lower.actionsBottom < lower.dockTop);
    await page.screenshot({path: path.join(output, 'forensic-acquisition-actions.png')});

    await page.evaluate(() => {
      const form = document.querySelector('[data-acquisition-form]');
      form.addEventListener('submit', event => event.preventDefault(), {once: true});
      form.dispatchEvent(new Event('submit', {bubbles: true, cancelable: true}));
    });
    assert.equal(await page.locator('[data-acquisition-status]').getAttribute('data-state'), 'submitting');
    assert.match(await page.locator('[data-acquisition-status]').innerText(), /validating the source and authorization/i);

    await page.reload({waitUntil: 'networkidle'});
    await page.locator('[name=source_description]').fill('Validation-only request');
    await Promise.all([
      page.waitForLoadState('networkidle'),
      page.locator('[data-acquisition-submit]').click(),
    ]);
    assert.ok(await page.locator('.field-error').count() >= 2);
    assert.match(await page.locator('body').innerText(), /authorization confirmation is required/i);
    assert.equal(new URL(page.url()).pathname, '/forensic-tools/acquisition');

    const result = {
      viewport: {width: 1536, height: 960},
      sections: 5,
      investigations: investigations.length,
      fileSelection: 'PASS',
      supportedOptions: 'PASS',
      optionalNotes: 'PASS',
      requiredValidation: 'PASS',
      loadingState: 'PASS',
      fieldOverlapCount: geometry.overlaps.length,
      minimumFieldChildGap: geometry.minChildGap,
      fieldGap: geometry.fieldGap,
      sectionSpacing: geometry.sectionMargin,
      typography: geometry.typography,
      equalInformationCards: true,
      horizontalOverflow: false,
      lowerActionsClearOfDock: true,
      consoleErrors,
      requestFailures,
      httpErrors,
    };
    fs.writeFileSync(path.join(output, 'verification.json'), JSON.stringify(result, null, 2));
    const relevantConsoleErrors = consoleErrors.filter(error => !error.location.url.endsWith('/favicon.ico'));
    const relevantHttpErrors = httpErrors.filter(error => !error.url.endsWith('/favicon.ico'));
    assert.deepEqual(relevantConsoleErrors, []);
    assert.deepEqual(requestFailures, []);
    assert.deepEqual(relevantHttpErrors, []);
    process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
  } finally {
    if (browser) await browser.close();
    stopServer();
  }
})().catch(error => {
  stopServer();
  console.error(error);
  process.exitCode = 1;
});
