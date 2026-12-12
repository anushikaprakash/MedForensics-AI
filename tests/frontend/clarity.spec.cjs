/* Clarity, actual viewport/DPR and stable-shell audit of the real Flask UI. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require(process.env.MF_PLAYWRIGHT_MODULE || path.join(process.env.USERPROFILE,'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
const base=process.env.MF_UI_BASE_URL;
const stage=process.argv.includes('--before')?'before':'after';
const out=path.resolve(process.env.MF_UI_OUTPUT || 'outputs/frontend-clarity-20261019',stage);

function inspect() {
 const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom};};
 const visible=e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden'&&!e.closest('.sr-only,[hidden],details:not([open]) > :not(summary)');
 const foreground=[...document.querySelectorAll('.mono-topbar *,.mono-dock *,.command-grid *,.settings-grid *')].filter(visible);
 const text=foreground.filter(e=>[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())&&!e.closest('svg'));
 const fonts=text.map(e=>{const s=getComputedStyle(e);return {tag:e.tagName,class:e.className,text:e.textContent.trim().slice(0,80),size:parseFloat(s.fontSize),weight:s.fontWeight,family:s.fontFamily,color:s.color,lineHeight:s.lineHeight};});
 const effects=[document.body,document.querySelector('main'),document.querySelector('.mono-topbar'),document.querySelector('.mono-dock'),...foreground].filter(Boolean).map(e=>{const s=getComputedStyle(e);return {class:e.className,filter:s.filter,backdrop:s.backdropFilter,opacity:s.opacity,transform:s.transform,zoom:s.zoom};}).filter(s=>s.filter!=='none'||s.backdrop!=='none'||s.opacity!=='1'||s.transform!=='none'||s.zoom!=='1');
 const cards=[...document.querySelectorAll('.command-grid > *,.command-left > *,.command-right > *,.settings-grid > *')].filter(visible).map(e=>({class:e.className,...rect(e)}));
 const overlaps=[];
 for(const parent of document.querySelectorAll('.command-grid,.command-left,.command-right,.settings-grid')) {
  const children=[...parent.children].filter(visible);
  for(let i=0;i<children.length;i++)for(let j=i+1;j<children.length;j++){
   const a=rect(children[i]),b=rect(children[j]);
   if(a.x<b.right-1&&a.right>b.x+1&&a.y<b.bottom-1&&a.bottom>b.y+1)overlaps.push([children[i].className,children[j].className]);
  }
 }
 const dock=document.querySelector('.mono-dock');const d=rect(dock);
 const clipped=[...document.querySelectorAll('.settings-grid input,.settings-grid select,.settings-grid dd,.dock-links > a,.mono-topbar input')].filter(visible).filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.className||e.tagName);
 const artwork=[...document.querySelectorAll('.original-heart-scene,.settings-artwork')].map(e=>({class:e.className,...rect(e),background:getComputedStyle(e).backgroundImage,size:getComputedStyle(e).backgroundSize}));
 const styles=['.mono-search','.mono-dock','.glass-card','.settings-fields dd','.notification-list small','.dock-status small','.hero-brandline h1','.settings-hero h1','.overview-stats strong','.status-stats strong'].map(selector=>{const e=document.querySelector(selector);if(!e)return null;const s=getComputedStyle(e);return {selector,font:s.fontFamily,size:s.fontSize,color:s.color,background:s.backgroundColor,backdrop:s.backdropFilter,filter:s.filter,weight:s.fontWeight};}).filter(Boolean);
 const rgb=s=>(s.match(/[\d.]+/g)||[]).map(Number);
 const luminance=c=>c.slice(0,3).map(n=>{n/=255;return n<=.04045?n/12.92:((n+.055)/1.055)**2.4;}).reduce((sum,n,i)=>sum+n*[.2126,.7152,.0722][i],0);
 const ratio=(a,b)=>{const x=luminance(a),y=luminance(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);};
 const contrast=[...document.querySelectorAll('.notification-list small,.setting-list small,.settings-fields dt,.settings-fields dd,.preference-grid small,.preference-grid strong,.audit-row > span,.overview-stats small,.case-bars small,.chart-key > span,.ai-chart-row li,.risk-content li,.status-stats small,.status-card footer small,.dock-status small,.dock-links > a')].filter(visible).map(e=>{
  let colors=[];let p=e;
  while(p){const s=getComputedStyle(p);const bg=rgb(s.backgroundColor);if(bg.length===3||bg[3]===1){colors=[bg];break;}if(s.backgroundImage.startsWith('linear-gradient')&&!s.backgroundImage.includes('url(')){colors=[...s.backgroundImage.matchAll(/rgb\([^)]+\)/g)].map(m=>rgb(m[0]));if(colors.length)break;}p=p.parentElement;}
  const s=getComputedStyle(e);return {class:e.className||e.tagName,color:s.color,background:colors,ratio:colors.length?Math.min(...colors.map(c=>ratio(rgb(s.color),c))):null,text:e.textContent.trim().slice(0,50)};
 });
 return {route:location.pathname,viewport:[innerWidth,innerHeight],dpr:devicePixelRatio,minimumFont:Math.min(...fonts.map(f=>f.size)),fonts,effects,cards,overlaps,clipped,artwork,styles,contrast,dock:d,dockLinks:[...document.querySelectorAll('.dock-links > a')].map(rect),dockOverflow:[...dock.children].filter(visible).filter(e=>{const r=rect(e);return r.x<d.x-1||r.right>d.right+1||r.y<d.y-1||r.bottom>d.bottom+1;}).map(e=>e.className),pageOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth,photoAvatars:document.querySelectorAll('.reference-avatar,.mono-account img,.settings-profile img,.lead-person img').length,logoRaster:!!document.querySelector('.mono-brand-mark image')};
}

(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({headless:true,channel:'msedge'});
 const audits=[],errors=[],checks=[];
 try {
  const sizes=process.argv.includes('--tall-capture')?[[1448,1440,1]]:[[1448,1086,1],[1536,864,1],[1920,1080,1],[3840,2160,1],[1920,1080,2],[768,1024,1],[390,844,1]];
  for(const [width,height,dpr] of sizes.filter((_,i)=>!process.argv.includes('--reference-only')||i===0)) {
   const context=await browser.newContext({viewport:{width,height},deviceScaleFactor:dpr});
   const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
   await page.goto(base+'/login');
   await page.locator('[name=username]').fill(process.env.MF_UI_USERNAME);
   await page.locator('[name=password]').fill(process.env.MF_UI_PASSWORD);
   await Promise.all([page.waitForURL(u=>!u.pathname.includes('login')),page.locator('[type=submit]').click()]);
   for(const [name,route] of [['dashboard','/'],['settings','/account'],...(width===1536?[['cases','/cases-and-incidents']]:[])]) {
    const response=await page.goto(base+route,{waitUntil:'networkidle'});assert.equal(response.status(),200);
    const audit={name,...await page.evaluate(inspect)};audits.push(audit);
    const label=`${name}-${width}x${height}-dpr${dpr}`;
    await page.screenshot({path:path.join(out,label+'.png')});
    if(process.argv.includes('--tall-capture'))await page.screenshot({path:path.join(out,name+'-complete.png')});
    if(width===1448)await page.screenshot({path:path.join(out,name+'-full.png'),fullPage:true});
    if(width===1536||width===1448){await page.locator('.mono-dock').screenshot({path:path.join(out,name+'-navigation.png')});if(name==='dashboard')await page.locator('.mono-topbar').screenshot({path:path.join(out,'shared-header.png')});}
    const clearance=await page.evaluate(()=>{scrollTo(0,document.documentElement.scrollHeight);const last=[...document.querySelector('main').children].filter(e=>e.getBoundingClientRect().height).at(-1);return document.querySelector('.mono-dock').getBoundingClientRect().top-last.getBoundingClientRect().bottom;});
    audit.bottomClearance=clearance;
    if(width===1448)await page.screenshot({path:path.join(out,name+'-bottom.png')});
   }
   await context.close();
  }
  if(stage==='after'&&!process.argv.includes('--reference-only')) {
   const context=await browser.newContext({viewport:{width:1536,height:864}});const page=await context.newPage();
   await page.goto(base+'/login');await page.locator('[name=username]').fill(process.env.MF_UI_USERNAME);await page.locator('[name=password]').fill(process.env.MF_UI_PASSWORD);
   await Promise.all([page.waitForURL(u=>!u.pathname.includes('login')),page.locator('[type=submit]').click()]);
   await page.locator('.mono-account summary').click();assert.ok(await page.locator('.mono-account .mono-popover').isVisible());
   await page.locator('.mono-account a').click();await page.waitForURL(base+'/account');checks.push('Neutral account control opens profile menu and working Settings action');
   await page.locator('[data-theme-option=dark]').click();assert.equal(await page.locator('html').getAttribute('data-color-scheme'),'dark');
   await page.locator('[data-theme-option=light]').click();await page.locator('[data-density-select]').selectOption('compact');assert.equal(await page.locator('html').getAttribute('data-density'),'compact');await page.locator('[data-density-select]').selectOption('comfortable');
   await page.locator('[data-audit-preview-row]').first().waitFor({state:'visible'});checks.push('Theme/density controls and existing authorized audit data');
   await page.waitForFunction(()=>!document.querySelector('[data-account-connector-status]').textContent.includes('Checking'),{},{timeout:20000});
   const first=await page.locator('[data-account-connector-status]').innerText();assert.ok(first&&!first.includes('Checking'));checks.push('Real connector API settles into a truthful status: '+first);
   const statusPath=new URL(await page.locator('[data-account-connector-status]').getAttribute('data-status-url'),base).pathname;
   await page.route('**'+statusPath,r=>r.abort('failed'));await page.reload();await page.waitForFunction(()=>document.querySelector('[data-account-connector-status]').textContent==='Unavailable');
   checks.push('Connector network failure displays Unavailable (browser-only failure injection)');await page.unroute('**'+statusPath);
   await page.locator('.dock-links > a').first().click();await page.waitForURL(base+'/');
   await page.locator('.command-hero .black-pill').click();await page.waitForURL(base+'/investigations/start');checks.push('Dashboard Start Investigation action');
   await page.goto(base+'/');const recent=page.locator('.case-photo-card').first();if(await recent.count()){await recent.click();assert.ok(!page.url().endsWith('/'));checks.push('Real recent-case destination');}
   await page.goto(base+'/account');await page.locator('.integrations-card a').filter({hasText:'Open'}).click();await page.waitForURL(base+'/forensic-tools');checks.push('Settings Forensic Tools action');
   await page.locator('.dock-links > a').nth(1).click();await page.waitForURL(base+'/cases-and-incidents');checks.push('Shared Cases action');
   await context.close();
  }
 }finally{fs.writeFileSync(path.join(out,'clarity-audit.json'),JSON.stringify({audits,checks,errors},null,2));await browser.close();}
 const issues=[];
 for(const a of audits){if(a.minimumFont<14)issues.push(a.name+' undersized');if(a.pageOverflow||a.overlaps.length||a.dockOverflow.length||a.clipped.length)issues.push(a.name+' geometry '+JSON.stringify([a.viewport,a.overlaps,a.dockOverflow,a.clipped]));if(a.bottomClearance<24)issues.push(a.name+' clearance');if(stage==='after'&&['dashboard','settings'].includes(a.name)){if(a.photoAvatars||a.logoRaster)issues.push(a.name+' raster identity');const bad=a.effects.filter(e=>e.backdrop!=='none'||/blur|opacity/.test(e.filter)||e.opacity!=='1'||e.zoom!=='1'||/matrix\((?!1, 0, 0, 1,)/.test(e.transform));if(bad.length)issues.push(a.name+' effects '+JSON.stringify(bad));const low=a.contrast.filter(c=>c.ratio!==null&&c.ratio<4.5);if(low.length)issues.push(a.name+' contrast '+JSON.stringify(low));for(const art of a.artwork){const desired=a.name==='dashboard'?605/357:510/224;if(Math.abs(art.width/art.height-desired)>.01)issues.push(a.name+' artwork proportions');}}}
 const nav=audits.filter(a=>a.viewport[0]===1536);const navDifferences=nav.map(a=>({route:a.route,dockDelta:Math.max(...Object.keys(a.dock).map(k=>Math.abs(a.dock[k]-nav[0].dock[k]))),linkDelta:Math.max(...a.dockLinks.flatMap((r,i)=>Object.keys(r).map(k=>Math.abs(r[k]-nav[0].dockLinks[i][k]))))}));
 fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({stage,audits:audits.length,checks,issues,errors,navDifferences},null,2));
 console.log(JSON.stringify({stage,audits:audits.length,checks,issues,errors,navDifferences},null,2));
 if(stage==='after'){assert.deepEqual(errors,[]);assert.deepEqual(issues,[]);assert.ok(navDifferences.every(r=>r.dockDelta===0&&r.linkDelta===0));}
})().catch(e=>{console.error(e);process.exitCode=1;});
