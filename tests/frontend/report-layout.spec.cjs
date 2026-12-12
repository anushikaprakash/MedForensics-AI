/* Report-page layout verification against the isolated browser-QA database. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require(path.join(process.env.USERPROFILE, '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));

const base = process.env.MF_UI_BASE_URL;
const output = path.resolve(process.env.MF_UI_OUTPUT || 'outputs/report-layout');

function inspectReport() {
  const rect = element => {
    const value = element.getBoundingClientRect();
    return {x:value.x, y:value.y, width:value.width, height:value.height, right:value.right, bottom:value.bottom};
  };
  const cards = [...document.querySelectorAll('.report-metric-card')].map(card => {
    const icon = rect(card.querySelector('.report-metric-icon'));
    const copy = rect(card.querySelector('.report-metric-copy'));
    const arrow = rect(card.querySelector('.report-metric-arrow'));
    const bounds = rect(card);
    return {
      bounds, icon, copy, arrow,
      iconCopyGap: copy.x - icon.right,
      copyArrowGap: arrow.x - copy.right,
      contained: icon.x >= bounds.x && copy.x >= bounds.x && arrow.right <= bounds.right + 1,
    };
  });
  const identity = [...document.querySelectorAll('.report-identity-item')].map(item => {
    const icon = rect(item.querySelector('.report-identity-icon'));
    const copy = rect(item.querySelector('.report-identity-copy'));
    return {icon, copy, gap: copy.x - icon.right};
  });
  const lowerCards = [...document.querySelectorAll('.report-lower-grid > article')].map(rect);
  const dock = rect(document.querySelector('.mono-dock'));
  return {
    viewport: [innerWidth, innerHeight],
    pageOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
    cards,
    identity,
    lowerCards,
    dock,
    mainPaddingBottom: getComputedStyle(document.querySelector('main')).paddingBottom,
  };
}

(async () => {
  fs.mkdirSync(output, {recursive:true});
  const browser = await chromium.launch({headless:true, channel:'msedge'});
  const results = [];
  try {
    for (const [width, height] of [[1920, 1010], [1440, 1000], [1024, 900], [768, 900]]) {
      const context = await browser.newContext({viewport:{width, height}, deviceScaleFactor:1});
      const page = await context.newPage();
      await page.goto(base + '/login');
      await page.locator('[name=username]').fill(process.env.MF_UI_USERNAME);
      await page.locator('[name=password]').fill(process.env.MF_UI_PASSWORD);
      await Promise.all([
        page.waitForURL(url => !url.pathname.includes('/login')),
        page.locator('[type=submit]').click(),
      ]);
      const response = await page.goto(base + '/investigations/7?tab=report', {waitUntil:'networkidle'});
      assert.equal(response.status(), 200);
      assert.ok(!page.url().includes('/login'));
      const audit = await page.evaluate(inspectReport);
      assert.equal(audit.pageOverflow, false, `${width}px page has horizontal overflow`);
      assert.equal(audit.cards.length, 5);
      assert.equal(audit.identity.length, 4);
      for (const [index, card] of audit.cards.entries()) {
        assert.ok(card.iconCopyGap >= 10, `${width}px card ${index + 1} icon/copy gap ${card.iconCopyGap}`);
        assert.ok(card.copyArrowGap >= 8, `${width}px card ${index + 1} copy/arrow gap ${card.copyArrowGap}`);
        assert.ok(card.contained, `${width}px card ${index + 1} content escapes card`);
      }
      for (const [index, item] of audit.identity.entries()) {
        assert.ok(item.gap >= 12, `${width}px identity ${index + 1} icon/copy gap ${item.gap}`);
      }
      await page.screenshot({path:path.join(output, `report-${width}x${height}.png`), fullPage:true});
      results.push(audit);
      await context.close();
    }
  } finally {
    fs.writeFileSync(path.join(output, 'report-layout-audit.json'), JSON.stringify(results, null, 2));
    await browser.close();
  }
  console.log(JSON.stringify({viewports:results.map(result => result.viewport), status:'passed'}, null, 2));
})().catch(error => { console.error(error); process.exitCode = 1; });
