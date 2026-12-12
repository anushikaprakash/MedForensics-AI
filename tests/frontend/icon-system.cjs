const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');

module.exports = async ({page, base, out, results, settled}) => {
  const pages = [
    ['dashboard', '/', 'Dashboard', 1448, 1086],
    ['cases', '/cases-and-incidents', 'Cases', 1672, 941],
    ['evidence', '/investigations/current?tab=evidence', 'Evidence', 1672, 941],
    ['report', '/investigations/current?tab=report', 'Reports', 1672, 941],
    ['settings', '/account', 'Settings', 1448, 1086],
    ['forensic-tools', '/forensic-tools', null, 1672, 941],
  ];
  const audit = {family: 'MedForensics Soft', viewport: [1536, 864], pages: [], failures: []};
  page.setDefaultTimeout(15000);

  for (const [name, route, activeLabel, width, height] of pages) {
    await page.setViewportSize({width, height});
    const response = await page.goto(base + route, {waitUntil: 'load'});
    assert.ok(response && response.ok(), `${name} did not render successfully`);
    await settled(page);
    await page.screenshot({path: path.join(out, `${name}.png`)});
    await page.locator('.mono-dock').screenshot({path: path.join(out, `${name}-navigation.png`)});
    if (name === 'report') {
      await page.locator('.report-actions-panel').scrollIntoViewIfNeeded();
      await page.screenshot({path: path.join(out, 'report-actions.png')});
    }
    if (name === 'settings') {
      await page.locator('.audit-preview').scrollIntoViewIfNeeded();
      await page.screenshot({path: path.join(out, 'settings-lower.png')});
    }

    const inspection = await page.evaluate(({activeLabel}) => {
      const parse = value => (value.match(/[\d.]+/g) || []).slice(0, 3).map(Number);
      const grayscale = value => { const c = parse(value); return c.length === 3 && Math.max(...c) - Math.min(...c) <= 3; };
      const icons = [...document.querySelectorAll('svg.icon')];
      const relevant = [...document.querySelectorAll('.mono-topbar svg.icon,.mono-dock svg.icon,.connected-stage-nav svg.icon,.report-identity-bar svg.icon,.report-metric-grid svg.icon,.report-actions-panel svg.icon,.settings-grid svg.icon,.cases-table-card svg.icon,.case-summary-row svg.icon')];
      const active = document.querySelector('.dock-links > a.active, .dock-more > summary.active');
      const activeStyle = active ? getComputedStyle(active) : null;
      return {
        url: location.pathname + location.search,
        iconCount: icons.length,
        iconNames: [...new Set(icons.map(icon => icon.dataset.icon))].sort(),
        invalidViewBoxes: icons.filter(icon => icon.getAttribute('viewBox') !== '0 0 24 24').length,
        missingSoftGeometry: icons.filter(icon => !icon.querySelector('.icon-soft') && !['arrow','back','forward','chevron'].includes(icon.dataset.icon)).map(icon => icon.dataset.icon),
        nonMonochromeIcons: relevant.filter(icon => !grayscale(getComputedStyle(icon).color)).map(icon => ({name: icon.dataset.icon, color: getComputedStyle(icon).color})),
        rasterUiIcons: document.querySelectorAll('.mono-topbar img,.mono-dock img,.connected-stage-nav img,.report-metric-grid img,.report-actions-panel img,.settings-grid .glass-card img,.cases-table-card img').length,
        textGlyphUtilities: [...document.querySelectorAll('a,button,summary')].filter(node => /[→›⌄]/.test([...node.childNodes].filter(n => n.nodeType === Node.TEXT_NODE).map(n => n.textContent).join(''))).map(node => node.textContent.trim().slice(0, 80)),
        activeLabel: active?.innerText.trim() || null,
        expectedActiveLabel: activeLabel,
        activeBackground: activeStyle?.backgroundColor || null,
        activeColor: activeStyle?.color || null,
        activeBackgroundMonochrome: activeStyle ? grayscale(activeStyle.backgroundColor) : false,
        activeForegroundMonochrome: activeStyle ? grayscale(activeStyle.color) : false,
        dockHeight: document.querySelector('.mono-dock')?.getBoundingClientRect().height || 0,
        dockIconBaselines: [...document.querySelectorAll('.dock-links > a > svg.icon,.dock-more > summary > svg.icon')].map(icon => Math.round(icon.getBoundingClientRect().y + icon.getBoundingClientRect().height / 2)),
        reportMetricIcons: document.querySelectorAll('.report-metric-grid article > span > svg.icon').length,
        reportActionIcons: document.querySelectorAll('.report-actions-panel :is(a,button) > svg.icon').length,
        settingsHeadingIcons: document.querySelectorAll('.settings-grid .glass-card > header h2 > svg.icon').length,
        caseActionIcons: document.querySelectorAll('.case-more-filters summary svg.icon,.cases-table-card .round-action svg.icon').length,
        evidenceActionIcons: document.querySelectorAll('.mono-workspace-evidence main svg.icon').length,
      };
    }, {activeLabel});

    const checks = {
      svgFamilyPresent: inspection.iconCount >= 8,
      viewBoxesConsistent: inspection.invalidViewBoxes === 0,
      monochrome: inspection.nonMonochromeIcons.length === 0,
      noRasterUiIcons: inspection.rasterUiIcons === 0,
      noTextGlyphUtilities: inspection.textGlyphUtilities.length === 0,
      correctActiveItem: activeLabel === null || inspection.activeLabel === activeLabel,
      activePillMonochrome: inspection.activeBackgroundMonochrome && inspection.activeForegroundMonochrome,
      dockCompact: inspection.dockHeight >= 56 && inspection.dockHeight <= 76,
      dockBaselineAligned: Math.max(...inspection.dockIconBaselines) - Math.min(...inspection.dockIconBaselines) <= 1,
    };
    if (name === 'report') Object.assign(checks, {reportMetricIcons: inspection.reportMetricIcons === 5, reportActionIcons: inspection.reportActionIcons >= 8});
    if (name === 'settings') checks.settingsHeadingIcons = inspection.settingsHeadingIcons === 7;
    if (name === 'cases') checks.caseActionIcons = inspection.caseActionIcons >= 3;
    if (name === 'evidence') checks.evidenceActionIcons = inspection.evidenceActionIcons >= 6;
    const failures = Object.entries(checks).filter(([, value]) => !value).map(([key]) => key);
    audit.pages.push({...inspection, checks, failures});
    audit.failures.push(...failures.map(check => ({page: name, check})));
    if (name === 'report') {
      const detailHref = await page.locator('.report-actions-panel .primary-report-action').getAttribute('href');
      if (detailHref) {
        await page.goto(new URL(detailHref, base).href, {waitUntil: 'load'});
        await page.screenshot({path: path.join(out, 'report-detail.png')});
        const neutralMetadata = await page.locator('.detail-grid > div').evaluateAll(cards => cards.every(card => {
          const channels = (getComputedStyle(card).backgroundColor.match(/[\d.]+/g) || []).slice(0, 3).map(Number);
          return channels.length === 3 && Math.max(...channels) - Math.min(...channels) <= 3;
        }));
        if (!neutralMetadata) audit.failures.push({page: 'report-detail', check: 'neutralMetadataSurfaces'});
      }
    }
  }

  fs.writeFileSync(path.join(out, 'icon-system-audit.json'), JSON.stringify(audit, null, 2));
  results.interactions.push({control: 'MedForensics Soft icon audit', status: audit.failures.length ? 'FAIL' : 'PASS', evidence: `${audit.pages.length} primary pages and dock captures`});
  assert.deepEqual(audit.failures, []);
};
