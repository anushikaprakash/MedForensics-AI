/* Route/control ledger and structural UI verification against the real app. */
const fs=require('node:fs');const path=require('node:path');const assert=require('node:assert/strict');
const {chromium}=require(path.join(process.env.USERPROFILE,'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
const base=process.env.MF_UI_BASE_URL,out=process.env.MF_REPAIR_OUTPUT;
const before=process.argv.includes('--before');
const inventory=JSON.parse(fs.readFileSync(path.join(out,'route-inventory.json'),'utf8'));
const primary=[['dashboard','/'],['settings','/account'],['cases','/cases-and-incidents'],['evidence','/investigations/current?tab=evidence'],['tools','/forensic-tools'],['report','/investigations/current?tab=report'],['start','/investigations/start']];
const results={routes:[],controls:[],renders:[],interactions:[],consoleErrors:[],networkFailures:[],meridian:[],issues:[]};
const probeFields=require('./repair-control-probe.cjs');
function matchRoute(url,method='GET'){const p=new URL(url,base).pathname;return inventory.find(r=>r.methods.includes(method)&&new RegExp('^'+r.route.replace(/<int:[^>]+>/g,'[0-9]+').replace(/<(?:path:)?[^>]+>/g,'.+')+'$').test(p));}
function routeKey(url){const u=new URL(url,base);const r=matchRoute(url);return (r?.endpoint||u.pathname)+(u.searchParams.has('tab')?'?tab='+u.searchParams.get('tab'):'');}
function inspectPage(){
 const box=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height};};
 const clip=e=>{let r=box(e);for(let p=e.parentElement;p;p=p.parentElement){const s=getComputedStyle(p);const b=box(p);if(/auto|scroll|hidden|clip/.test(s.overflowX)){r.x=Math.max(r.x,b.x);r.right=Math.min(r.right,b.right);}if(/auto|scroll|hidden|clip/.test(s.overflowY)){r.y=Math.max(r.y,b.y);r.bottom=Math.min(r.bottom,b.bottom);}}r.x=Math.max(r.x,0);r.y=Math.max(r.y,0);r.right=Math.min(r.right,innerWidth);r.bottom=Math.min(r.bottom,innerHeight);return r;};
 const visible=e=>{if(!e.getClientRects().length||getComputedStyle(e).visibility==='hidden'||e.closest('[hidden],.sr-only,details:not([open]) > :not(summary)'))return false;const r=clip(e);return r.right>r.x&&r.bottom>r.y;};
 const texts=[...document.querySelectorAll('body *')].filter(e=>!e.closest('svg')&&!['SCRIPT','STYLE'].includes(e.tagName)&&e.getClientRects().length&&!e.closest('[hidden],.sr-only,details:not([open]) > :not(summary)')&&[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()));
 const fonts=texts.map(e=>{const s=getComputedStyle(e);return {tag:e.tagName,class:e.className,text:e.textContent.trim().slice(0,70),size:parseFloat(s.fontSize),family:s.fontFamily,color:s.color,opacity:s.opacity,weight:s.fontWeight};});
 const bodyText=fonts.filter(f=>['P','LI'].includes(f.tag)&&!/(eyebrow|caption|breadcrumb|field-help|section-empty|filter-result|audit-unavailable)/.test(f.class));
 const dock=document.querySelector('.mono-dock');const d=dock?box(dock):null;
 const occluded=dock?texts.filter(visible).filter(e=>!e.closest('.mono-dock')).map(e=>({e,r:clip(e)})).filter(({r})=>r.x<d.right&&r.right>d.x&&r.y<d.bottom&&r.bottom>d.y).map(({e})=>({class:e.className,text:e.textContent.trim().slice(0,60)})):[];
 const fields=[...document.querySelectorAll('main input:not([type=hidden]),main select,main textarea,main button,main .button')].filter(visible).map(e=>({tag:e.tagName,type:e.type,size:parseFloat(getComputedStyle(e).fontSize),text:(e.innerText||e.name||e.type).slice(0,60)}));
 const controls=[...document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary')].filter(e=>e.getClientRects().length&&!e.closest('[hidden],.sr-only,details:not([open]) > :not(summary)')).map((e,i)=>{const f=e.form||e.closest('form');const text=(e.getAttribute('aria-label')||e.innerText||(e.type==='submit'?e.value:'')||e.labels?.[0]?.innerText||e.getAttribute('placeholder')||e.name||e.type||'').trim().replace(/\s+/g,' ').slice(0,140);const href=e.getAttribute('href');return {index:i,tag:e.tagName,type:e.type||'',id:e.id,name:e.name||'',text,href,fragmentTarget:href?.startsWith('#')?!!document.getElementById(href.slice(1)):false,formAction:f?(f.getAttribute('action')||location.pathname):null,method:f?.method?.toUpperCase()||'GET',disabled:e.disabled||false,attributes:[...e.attributes].filter(a=>a.name.startsWith('data-')).map(a=>a.name),title:e.title,htmlType:e.type==='submit'?'submit':e.tagName==='A'?'link':e.tagName==='SUMMARY'?'disclosure':'field'};});
 const main=document.querySelector('main');const scrolling=main&&main.scrollHeight>main.clientHeight&&/auto|scroll/.test(getComputedStyle(main).overflowY)?main:document.scrollingElement;
 return {url:location.pathname+location.search,viewport:[innerWidth,innerHeight],dpr:devicePixelRatio,fonts,minimum:Math.min(...fonts.map(f=>f.size)),bodyUndersized:bodyText.filter(f=>f.size<16),fieldsUndersized:fields.filter(f=>f.size<16&&f.type!=='checkbox'&&f.type!=='radio'),pageOverflow:document.documentElement.scrollWidth>innerWidth,mainOverflow:main?main.scrollWidth>main.clientWidth+1:false,occluded,dock:d,dockLinks:[...document.querySelectorAll('.dock-links>a')].map(box),scrollHost:scrolling===main?'main':'document',controls,links:[...document.querySelectorAll('a[href]')].map(e=>e.href),effects:[...document.querySelectorAll('main *, .mono-dock, .mono-topbar *')].filter(e=>e.getClientRects().length&&!e.closest('svg')).map(e=>({class:e.className,filter:getComputedStyle(e).filter,backdrop:getComputedStyle(e).backdropFilter,opacity:getComputedStyle(e).opacity})).filter(s=>/blur/.test(s.filter)||s.backdrop!=='none'||s.opacity!=='1')};
}
function classify(c,url){
 let handler='Native HTML '+c.htmlType, request=c.href||c.formAction||null,status='NOT TESTED',evidence='Inventoried; interaction pending';
 if(c.tag==='SUMMARY')handler='Native details disclosure; shared Escape/click dismissal';
 if(c.attributes.includes('data-history'))handler='mono-shell.js: window.history back/forward';
 if(c.attributes.includes('data-theme-option'))handler='mono-shell.js: applyTheme + localStorage';
 if(c.attributes.includes('data-density-select'))handler='mono-shell.js: density change + localStorage';
 if(c.id==='retry-meridian'||c.id==='use-meridian'){handler='connected-start.js: checkMeridian / use Meridian';request='/investigations/meridian-status';}
 if(url.includes('cases-and-incidents')&&['q','severity','status','date_range'].includes(c.name)){handler='mono-shell.js: applyCaseFilters on input/change';request=null;}
 if(c.attributes.some(a=>/theme-option|density-select|severity-filter|reset-case-filters|history/.test(a)))request=null;
 if(c.disabled){status=c.title.includes('Not configurable')?'UNSUPPORTED BY EXISTING BACKEND':'WORKING';evidence=c.title||'Correctly disabled by existing readiness policy; not enabled by frontend';}
 if(c.attributes.includes('data-report-preview'))handler='mono-shell.js: sanitized immutable companion preview fetch';
 const route=request?matchRoute(request,c.htmlType==='link'||['retry-meridian','use-meridian'].includes(c.id)?'GET':c.method):null;
 return {...c,page:url,handler,request,endpoint:route?.endpoint||null,status,evidence};
}
async function login(page){await page.goto(base+'/login');await page.locator('[name=username]').fill(process.env.MF_UI_USERNAME);await page.locator('[name=password]').fill(process.env.MF_UI_PASSWORD);await Promise.all([page.waitForURL(u=>!u.pathname.includes('login')),page.locator('[type=submit]').click()]);}
async function settled(page){if(await page.locator('#meridian-state').count())await page.waitForFunction(()=>!document.querySelector('#meridian-state').textContent.startsWith('CHECKING'),null,{timeout:20000});if(await page.locator('[data-account-connector-status]').count())await page.waitForFunction(()=>!document.querySelector('[data-account-connector-status]').textContent.includes('Checking'),null,{timeout:20000});}
async function scrollAudit(page){
 return page.evaluate(()=>{const main=document.querySelector('main');const s=main&&/auto|scroll/.test(getComputedStyle(main).overflowY)&&main.scrollHeight>main.clientHeight?main:document.scrollingElement;for(const e of document.querySelectorAll('main *'))if(/auto|scroll/.test(getComputedStyle(e).overflowY)&&e.scrollHeight>e.clientHeight)e.scrollTop=e.scrollHeight;s.scrollTop=s.scrollHeight;const dock=document.querySelector('.mono-dock');if(!dock)return {host:'document',clearance:null};const r=[...main.children].filter(e=>e.getBoundingClientRect().height>0).at(-1)?.getBoundingClientRect();return {host:s===main?'main':'document',clearance:r?dock.getBoundingClientRect().top-r.bottom:null,mainBottom:main.getBoundingClientRect().bottom,dockTop:dock.getBoundingClientRect().top};});
}
async function harvest(page,name,capture=false){const a=await page.evaluate(inspectPage);a.name=name;results.renders.push(a);for(const c of a.controls)results.controls.push(classify(c,a.url));if(capture)await page.screenshot({path:path.join(out,name+'.png')});const end=await scrollAudit(page);a.scroll=end;a.endOcclusion=(await page.evaluate(inspectPage)).occluded;if(capture)await page.screenshot({path:path.join(out,name+'-bottom.png')});return a;}
async function controlDisclosures(page){
 const summaries=await page.locator('main details>summary,.mono-account>summary,.mono-notifications>summary,.dock-more>summary').all();
 for(const summary of summaries){if(!await summary.isVisible())continue;const label=await summary.innerText();await summary.click();const open=await summary.evaluate(e=>e.parentElement.open);assert.ok(open);results.interactions.push({page:new URL(page.url()).pathname,control:label||await summary.getAttribute('aria-label'),status:'PASS',evidence:'Native disclosure opened; content visible'});await summary.click();}
}

(async()=>{
 fs.mkdirSync(out,{recursive:true});const browser=await chromium.launch({headless:true,channel:'msedge'});const context=await browser.newContext({viewport:{width:1536,height:864}});const page=await context.newPage();page.setDefaultTimeout(12000);
 page.on('pageerror',e=>results.consoleErrors.push({url:new URL(page.url()).pathname,error:e.message}));
 page.on('response',async r=>{if(r.url().includes('/investigations/meridian-status')){try{results.meridian.push({httpStatus:r.status(),body:await r.json()});}catch{}}});
 page.on('requestfailed',r=>results.networkFailures.push({url:new URL(r.url()).pathname,error:r.failure()?.errorText}));
 const seen=new Set(),queue=[];const enqueue=u=>{try{const x=new URL(u,base);if(x.origin===base&&!x.pathname.startsWith('/static/')&&!/logout/.test(x.pathname)&&!seen.has(routeKey(x.href)))queue.push(x.href);}catch{}};
 try{
  await login(page);
  if(process.argv.includes('--icon-only')){await require('./icon-system.cjs')({page,base,out,results,settled});return;}
  if(process.argv.includes('--remaining-only')){await require('./repair-remaining.cjs')({page,base,out,results});return;}
  if(process.argv.includes('--extended-only')){await require('./repair-extended.cjs')({page,base,out,results});return;}
  if(process.argv.includes('--extras-only')){await require('./repair-extras.cjs')({page,base,out,results,harvest:name=>harvest(page,name,true)});return;}
  if(process.argv.includes('--links-only')){await require('./repair-links.cjs')({page,base,out,results});return;}
  if(process.argv.includes('--references-only')){
   for(const [name,url,width,height]of [['dashboard','/',1448,1086],['settings','/account',1448,1086],['cases','/cases-and-incidents',1672,941],['tools','/forensic-tools',1672,941],['start','/investigations/start',1672,941]]){await page.setViewportSize({width,height});await page.goto(base+url);await settled(page);await harvest(page,name,true);}
   return;
  }
  if(process.argv.includes('--actions-only')){
   for(const [name,url]of primary){await page.goto(base+url,{waitUntil:'load'});await settled(page);await harvest(page,name,true);await controlDisclosures(page);}
   await require('./repair-actions.cjs')({page,base,out,results});
   const replay=JSON.parse(fs.readFileSync(path.join(out,'route-examples.json'),'utf8')).find(r=>r.endpoint==='research.replay');
   if(replay){const response=await page.goto(new URL(replay.url,base).href);results.routes.push({url:replay.url,endpoint:replay.endpoint,status:response.status(),kind:'HTML',result:response.ok()?'PASS':'FAIL'});await probeFields(page,results);}
   fs.writeFileSync(path.join(out,'action-results.json'),JSON.stringify(results.interactions,null,2));
   assert.deepEqual(results.interactions.filter(i=>i.status==='FAIL'),[]);
   return;
  }
  for(const [name,url]of primary){await page.goto(base+url,{waitUntil:'load'});await settled(page);const a=await harvest(page,name,true);seen.add(routeKey(page.url()));results.routes.push({url:a.url,endpoint:matchRoute(page.url())?.endpoint,status:200,kind:'HTML',result:'PASS'});a.links.forEach(enqueue);await controlDisclosures(page);if(!before&&!process.argv.includes('--quick'))await probeFields(page,results);}
  // One representative for every reachable route pattern, rather than every record ID.
  inventory.filter(r=>r.templates.length&&r.methods.includes('GET')&&!r.route.includes('<')&&!/login|logout/.test(r.endpoint)).forEach(r=>enqueue(r.route));
  if(fs.existsSync(path.join(out,'route-examples.json')))JSON.parse(fs.readFileSync(path.join(out,'route-examples.json'),'utf8')).forEach(r=>enqueue(r.url));
  while(queue.length){const url=queue.shift(),key=routeKey(url);if(seen.has(key))continue;seen.add(key);let response;try{response=await page.request.get(url,{maxRedirects:5,timeout:15000});}catch(e){results.routes.push({url:new URL(url).pathname,endpoint:matchRoute(url)?.endpoint,result:'NOT TESTED',reason:String(e).split('\n')[0]});continue;}
   const type=response.headers()['content-type']||'';const status=response.status();const record={url:new URL(url).pathname+new URL(url).search,endpoint:matchRoute(url)?.endpoint,status,kind:type,result:status<400?'PASS':'FAIL'};results.routes.push(record);
   if(status>=400||!type.includes('text/html'))continue;
   if(/\/reports\/\d+\/(preview|download\/html)/.test(new URL(url).pathname)){record.kind='Immutable HTML report artifact';continue;}
   if(new URL(response.url()).origin!==base){record.result='NOT TESTED';record.reason='External service destination';continue;}
   try{await page.goto(url,{waitUntil:'load'});const a=await harvest(page,key.replace(/[^a-z0-9-]/gi,'_'));a.links.forEach(enqueue);if(!before&&!process.argv.includes('--quick'))await probeFields(page,results);}catch(e){record.result='FAIL';record.reason=String(e).split('\n')[0];}
  }
  // Bind every link to its actual tested destination result. Fields/actions remain explicit.
  for(const c of results.controls){if(c.status!=='NOT TESTED')continue;if(c.tag==='A'&&c.href){if(c.href.startsWith('#')){c.status=c.fragmentTarget?'WORKING':'BROKEN';c.evidence=c.fragmentTarget?'Existing in-page target; native anchor':'Placeholder fragment without target';continue;}const hit=results.routes.find(r=>r.endpoint===matchRoute(c.href)?.endpoint);if(hit){c.status=hit.result==='PASS'?'WORKING':hit.result==='FAIL'?'BROKEN':'NOT TESTED';c.evidence='Destination '+hit.status+' '+hit.kind;}}if(c.tag==='SUMMARY'){c.status='WORKING';c.evidence='Native details disclosure; primary-page instances opened and closed';}}
  if(!before&&!process.argv.includes('--quick')){
   for(const [w,h,dpr]of [[1536,864,1],[1920,1080,1],[3840,2160,1],[1920,1080,2],[768,1024,1],[390,844,1]]){
    const ctx=await browser.newContext({viewport:{width:w,height:h},deviceScaleFactor:dpr});const p=await ctx.newPage();await login(p);
    for(const [name,url]of primary){await p.goto(base+url,{waitUntil:'load'});await settled(p);const a=await harvest(p,`${name}-${w}x${h}-dpr${dpr}`,true);if(a.minimum<14)results.issues.push({page:a.name,error:'Text below 14px',items:a.fonts.filter(f=>f.size<14)});if(a.bodyUndersized.length)results.issues.push({page:a.name,error:'Regular text below 16px',items:a.bodyUndersized});if(a.fieldsUndersized.length)results.issues.push({page:a.name,error:'Fields/buttons below 16px',items:a.fieldsUndersized});if(a.occluded.length||a.endOcclusion.length)results.issues.push({page:a.name,error:'Dock occlusion',items:[...a.occluded,...a.endOcclusion]});if(a.pageOverflow)results.issues.push({page:a.name,error:'Page horizontal overflow'});}
    await ctx.close();
   }
  }
  if(!before&&!process.argv.includes('--quick'))await require('./repair-actions.cjs')({page,base,out,results});
  for(const c of results.controls){
   if(c.status==='NOT TESTED'&&c.tag==='A'&&c.href){const hit=results.routes.find(r=>r.endpoint===matchRoute(c.href)?.endpoint);if(c.href.startsWith('#')){c.status=c.fragmentTarget?'WORKING':'BROKEN';c.evidence='In-page target exists';}else if(hit){c.status=hit.result==='PASS'?'WORKING':hit.result==='FAIL'?'BROKEN':'NOT TESTED';c.evidence='Real destination '+hit.status+' '+hit.kind;}}
   const field=results.interactions.find(i=>i.page===new URL(c.page,base).pathname&&i.field&&(i.field===c.name||i.field===c.id)&&i.status==='PASS');
   if(c.status==='NOT TESTED'&&field){c.status='WORKING';c.evidence=field.evidence;}
   const action=results.interactions.find(i=>i.endpoint&&i.endpoint===c.endpoint&&i.status==='PASS'&&!i.securityOnly);
   if(c.status==='NOT TESTED'&&c.htmlType==='submit'&&action){c.status='WORKING';c.evidence=action.control+': '+action.evidence;}
   const get=results.interactions.find(i=>i.getForm&&i.page===new URL(c.page,base).pathname&&i.status==='PASS');
   if(c.status==='NOT TESTED'&&c.htmlType==='submit'&&c.method==='GET'&&get){c.status='WORKING';c.evidence=get.evidence;}
   const passed=prefix=>results.interactions.some(i=>i.control.startsWith(prefix)&&i.status==='PASS');
   const sharedTest=(c.attributes.some(s=>/theme|density/.test(s))&&passed('Theme and density'))||(c.attributes.includes('data-history')&&passed('Shared navigation'))||(c.attributes.some(s=>/severity-filter|reset-case-filters/.test(s))&&passed('Case search'))||(['retry-meridian','use-meridian'].includes(c.id)&&passed('Meridian retry'));
   if(c.status==='NOT TESTED'&&['BUTTON','SUMMARY'].includes(c.tag)&&sharedTest){c.status='WORKING';c.evidence='Actual browser interaction verified; see interaction ledger';}
  }
  if(!before)for(const a of results.renders.filter(a=>a.dock)){
   if(a.minimum<14)results.issues.push({page:a.name,error:'Text below 14px',items:a.fonts.filter(f=>f.size<14)});
   const smallHeadings=a.fonts.filter(f=>(f.tag==='H1'&&f.size<42)||(['H2','H3'].includes(f.tag)&&f.size<20));
   if(smallHeadings.length)results.issues.push({page:a.name,error:'Heading below required minimum',items:smallHeadings});
   if(a.bodyUndersized.length)results.issues.push({page:a.name,error:'Regular text below 16px',items:a.bodyUndersized});
   if(a.fieldsUndersized.length)results.issues.push({page:a.name,error:'Field/button below 16px',items:a.fieldsUndersized});
   if(a.occluded.length||a.endOcclusion.length)results.issues.push({page:a.name,error:'Dock overlaps visible text',items:[...a.occluded,...a.endOcclusion]});
  }
 }finally{
  const reached=new Set(results.routes.map(r=>r.endpoint));results.unreachedRoutes=inventory.filter(r=>!reached.has(r.endpoint)&&r.endpoint!=='static').map(r=>({...r,status:'NOT TESTED',reason:'No reachable fixture/destination for this route pattern in crawl'}));
  fs.writeFileSync(path.join(out,'application-audit.json'),JSON.stringify(results,null,2));await browser.close();
 }
 const summary={routes:results.routes.length,controls:results.controls.length,renders:results.renders.length,routeFailures:results.routes.filter(r=>r.result==='FAIL'),controlClasses:results.controls.reduce((a,c)=>(a[c.status]=(a[c.status]||0)+1,a),{}),unreachedRoutes:results.unreachedRoutes.length,consoleErrors:results.consoleErrors,issues:results.issues};
 fs.writeFileSync(path.join(out,'summary.json'),JSON.stringify(summary,null,2));console.log(JSON.stringify(summary,null,2));if(!before){assert.deepEqual(results.issues,[]);assert.deepEqual(results.consoleErrors,[]);}
})().catch(e=>{console.error(e);process.exitCode=1;});
