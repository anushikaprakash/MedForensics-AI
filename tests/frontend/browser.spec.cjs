/* Browser QA for the existing Flask frontend, including real saved records.
   Usage: python tests/frontend/run_browser_qa.py [--capture-only] */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require(process.env.MF_PLAYWRIGHT_MODULE ||
  path.join(process.env.USERPROFILE, '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
const base = process.env.MF_UI_BASE_URL;
const output = path.resolve(process.env.MF_UI_OUTPUT || 'outputs/frontend-reconstruction');
const routes = [
  ['dashboard', '/', 1448, 1086], ['settings', '/account', 1448, 1086],
  ['start', '/investigations/start', 1672, 941], ['tools', '/forensic-tools', 1672, 941],
  ['cases', '/cases-and-incidents', 1672, 941],
  ['evidence', '/investigations/current?tab=evidence', 1672, 941],
  ['report', '/investigations/current?tab=report', 1672, 941],
];

function inspectPage() {
  const visible = (e) => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && !e.closest('.sr-only,[hidden],details:not([open]) > :not(summary)');
  const rect = (e) => {const r=e.getBoundingClientRect(); return {x:r.x,y:r.y,width:r.width,height:r.height,bottom:r.bottom,right:r.right};};
  const texts = [...document.querySelectorAll('body *')].filter(e => visible(e) && [...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()) && !['SCRIPT','STYLE','SVG','PATH'].includes(e.tagName));
  const undersized = texts.filter(e => parseFloat(getComputedStyle(e).fontSize)<14).map(e=>({tag:e.tagName,class:e.className,text:e.textContent.trim().slice(0,60),size:getComputedStyle(e).fontSize}));
  const families = [...new Set(texts.map(e=>getComputedStyle(e).fontFamily))];
  const topLevel = [...document.querySelectorAll('.command-grid > *,.settings-grid > *,.start-investigation-layout > section,.start-investigation-layout > aside,.tool-card-grid > *')].filter(visible);
  const overlaps=[];
  for(let i=0;i<topLevel.length;i++) for(let j=i+1;j<topLevel.length;j++) {
    const a=rect(topLevel[i]),b=rect(topLevel[j]);
    if(a.x<b.right-1&&a.right>b.x+1&&a.y<b.bottom-1&&a.bottom>b.y+1) overlaps.push([topLevel[i].className,topLevel[j].className]);
  }
  const dock=document.querySelector('.mono-dock');
  const dockRect=rect(dock);
  const dockOverflow=[...dock.children].filter(e=>visible(e)).filter(e=>{const r=rect(e);return r.x<dockRect.x||r.right>dockRect.right||r.y<dockRect.y||r.bottom>dockRect.bottom;}).map(e=>e.className);
  return {url:location.pathname+location.search, title:document.title, viewport:[innerWidth,innerHeight],dockOverflow,
    pageOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth,
    undersized,families,overlaps,dock:dockRect,
    dockLinks:[...document.querySelectorAll('.dock-links > a')].map(rect),
    cards:topLevel.map(e=>({class:e.className,...rect(e)})),
    oldBrand:/MedForensics\s*AI/.test(document.body.innerText+' '+document.title),
    missingImages:[...document.images].filter(e=>!e.complete||!e.naturalWidth).map(e=>e.getAttribute('src')),
    overflowElements:[...document.querySelectorAll('main *')].filter(e=>visible(e)&&e.getBoundingClientRect().right>document.documentElement.clientWidth+1&&!e.closest('.table-shell,.mono-table-wrap')).slice(0,12).map(e=>({class:e.className,tag:e.tagName,...rect(e)}))};
}

(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const browser = await chromium.launch({headless:true,channel:'msedge'});
 const page = await browser.newPage({viewport:{width:1448,height:1086},deviceScaleFactor:1});
 const errors=[]; page.on('pageerror',e=>errors.push(e.message));
 const audits=[],checks=[];
 try {
  await page.goto(base+'/login');
  await page.locator('[name=username]').fill(process.env.MF_UI_USERNAME);
  await page.locator('[name=password]').fill(process.env.MF_UI_PASSWORD);
  await Promise.all([page.waitForURL(u=>!u.pathname.includes('login')),page.locator('[type=submit]').click()]);
  for(const [name,route,width,height] of routes.filter(r=>!process.argv.includes('--mobile-debug')||r[0]==='evidence')) {
   await page.setViewportSize(process.argv.includes('--mobile-debug') ? {width:390,height:844} : {width,height});
   const response=await page.goto(base+route,{waitUntil:'networkidle'});
   assert.equal(response.status(),200,route); assert.ok(!page.url().includes('/login'),route);
   await page.screenshot({path:path.join(output,name+'.png')});
   await page.screenshot({path:path.join(output,name+'-full.png'),fullPage:true});
   audits.push({name,...await page.evaluate(inspectPage)});
   const clearance=await page.evaluate(()=>{
    window.scrollTo(0,document.documentElement.scrollHeight);
    const last=[...document.querySelector('main').children].filter(e=>e.getBoundingClientRect().height>0).at(-1);
    return document.querySelector('.mono-dock').getBoundingClientRect().top-last.getBoundingClientRect().bottom;
   });
   assert.ok(clearance>=24,`Content clearance above dock: ${name} (${clearance})`);
   await page.evaluate(()=>window.scrollTo(0,0));
  }
  if(!process.argv.includes('--capture-only')&&!process.argv.includes('--mobile-debug')) {
   for(const [width,height] of [[1366,768],[1672,941],[768,1024],[390,844]]) {
    for(const [name,route] of routes) {
     await page.setViewportSize({width,height}); await page.goto(base+route,{waitUntil:'networkidle'});
     audits.push({name,...await page.evaluate(inspectPage)});
     if(width===390) await page.screenshot({path:path.join(output,name+'-mobile.png')});
    }
   }
   await page.setViewportSize({width:1672,height:941});
   await page.goto(base+'/cases-and-incidents');
   const first=await page.locator('[data-case-row]').first().getAttribute('data-search');
   if(first) {
    const query=first.match(/MF-\d{4}-\d+/i)?.[0]||first.split(' ').find(Boolean);
    await page.locator('[data-case-filter-form] [name=q]').fill(query);
    assert.ok(await page.locator('[data-case-row]:visible').count()>0);
    await page.locator('[data-case-filter-form] [name=q]').fill('no-record-can-have-this-8b1b924');
    assert.equal(await page.locator('[data-case-row]:visible').count(),0);
    assert.ok(await page.locator('[data-case-empty]').isVisible());
    await page.locator('[data-case-filter-form] [name=q]').fill('');
    await page.locator('[data-severity-filter=High]').click();
    assert.ok((await page.locator('[data-case-row]:visible').evaluateAll(rows=>rows.every(r=>r.dataset.severity==='High'))));
    await page.locator('[name=period]').selectOption('7');
    assert.ok(page.url().includes('period=7'));
    await page.locator('.case-more-filters summary').click();
    await page.locator('[data-reset-case-filters]').click();
    assert.equal(await page.locator('[data-case-filter-form] [name=q]').inputValue(),'');
    checks.push('Saved-record search, empty state, severity, date filter and reset');
   }
   await page.goto(base+'/account');
   await page.locator('[data-audit-preview-row]').first().waitFor({state:'visible'});
   assert.ok(await page.locator('[data-audit-preview-row]').count()<=3);
   checks.push('Settings audit preview reads the existing authorized audit list');
   await page.locator('[data-theme-option=dark]').click();
   await page.locator('.dock-links a').first().click();
   assert.equal(await page.locator('html').getAttribute('data-color-scheme'),'dark');
   await page.goto(base+'/account'); await page.locator('[data-theme-option=light]').click();
   await page.locator('[data-density-select]').selectOption('compact');
   assert.equal(await page.locator('html').getAttribute('data-density'),'compact');
   await page.locator('[data-density-select]').selectOption('comfortable');
   checks.push('Light/dark theme persists across routes; density selector works');
   await page.goto(base+'/forensic-tools');
   assert.equal(await page.locator('.tool-card').count(),6);
   await page.locator('.tool-card details summary').first().click();
   assert.ok(await page.locator('.tool-card details[open]').count());
   await page.locator('.acquisition-capabilities summary').click();
   assert.ok(await page.locator('.acquisition-truth').isVisible());
   await page.locator('.dock-more summary').click();
   await page.locator('.dock-more-menu a').first().click();
   assert.ok(page.url().endsWith('/forensic-tools'));
   checks.push('All six tools, expandable instructions/capabilities, Tools navigation');
   await page.goto(base+'/investigations/current?tab=report');
   const pdf=page.locator('.report-actions-panel a[href*="/pdf"]');
   if(await pdf.count()) {
    const response=await page.request.get(new URL(await pdf.getAttribute('href'),base).href);
    assert.equal(response.status(),200,'Saved PDF download');
    assert.ok((await response.body()).subarray(0,5).toString()==='%PDF-');
    checks.push('Existing saved PDF downloads through its authorized endpoint');
   }
   await page.goto(base+'/investigations/start');
   const statusResponse=page.waitForResponse(r=>r.url().includes('meridian-status'));
   await page.locator('#retry-meridian').click(); await statusResponse;
   await page.locator('#retry-meridian[aria-busy]').waitFor({state:'detached'});
   assert.equal(await page.locator('.loading').count(),0);
   await page.locator('#use-meridian').click();
   assert.ok((await page.locator('[name=application_url]').inputValue()).includes('127.0.0.1:5088'));
   checks.push('Actual connector-status API, retry, settled spinner, Meridian selector');
   // Protected form rejects an investigation without authorization. No saved source records mutate.
   await page.locator('[name=investigation_title]').fill('Frontend isolated validation');
   await page.locator('[name=application_name]').fill('Authorized application');
   await page.locator('[name=application_url]').fill('https://authorized-application.example');
   await page.locator('.start-investigation-layout [type=submit]').click();
   assert.ok(page.url().includes('/investigations/start'));
   checks.push('Investigation authorization remains required');
   await page.goto(base+'/'); const before=await page.locator('.mono-dock').boundingBox();
   await page.locator('.dock-links a').nth(1).click();
   assert.deepEqual(await page.locator('.mono-dock').boundingBox(),before);
   await page.locator('[data-history=back]').click(); await page.waitForURL(base+'/');
   await page.locator('[data-history=forward]').click(); await page.waitForURL(base+'/cases-and-incidents');
   await page.reload(); assert.deepEqual(await page.locator('.mono-dock').boundingBox(),before);
   checks.push('Dock geometry stable during navigation, back, forward and refresh');
   for(const tab of ['overview','ai','forensics']) {
    const response=await page.goto(base+'/investigations/current?tab='+tab,{waitUntil:'networkidle'});
    assert.equal(response.status(),200,tab);
    audits.push({name:'workspace-'+tab,...await page.evaluate(inspectPage)});
    await page.screenshot({path:path.join(output,'workspace-'+tab+'.png'),fullPage:true});
   }
   checks.push('Existing overview, AI and forensic investigation workspace routes');
  }
 } finally {
  fs.writeFileSync(path.join(output,'browser-audit.json'),JSON.stringify({audits,checks,errors},null,2));
  await browser.close();
 }
 console.log(JSON.stringify({captures:routes.length,audits:audits.length,checks,errors,issues:audits.filter(a=>a.pageOverflow||a.undersized.length||a.overlaps.length||a.oldBrand||a.missingImages.length).map(a=>({name:a.name,viewport:a.viewport,small:a.undersized,overflow:a.pageOverflow,overlaps:a.overlaps}))},null,2));
 assert.equal(errors.length,0,'Browser JavaScript errors');
 for(const audit of audits) {
  const label=`${audit.name} at ${audit.viewport.join('x')}`;
  assert.equal(audit.pageOverflow,false,'Horizontal page overflow: '+label);
  assert.equal(audit.undersized.length,0,'Text below 14px: '+label);
  assert.equal(audit.overlaps.length,0,'Sibling card overlap: '+label);
  assert.equal(audit.oldBrand,false,'Retired branding: '+label);
  assert.equal(audit.missingImages.length,0,'Missing image: '+label);
  assert.equal(audit.dockOverflow.length,0,'Dock child overflow: '+label);
 }
})().catch(e=>{console.error(e);process.exitCode=1});
