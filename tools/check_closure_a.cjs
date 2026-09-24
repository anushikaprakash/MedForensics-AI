/* Read-only browser audit of the running local app; no training or forensic execution. */
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const fs=require('node:fs');
const inventory=JSON.parse(fs.readFileSync('outputs/unified-ui/inventory.json','utf8'));
const ids=inventory.representative_ids;
const base=process.env.MF_BASE_URL||'http://127.0.0.1:5077';
function resolve(r){
 const bp=r.endpoint.split('.')[0];
 const runModel={ai_assistant:'AIAnalysisRun',reports:'ReportGenerationRun',research:'ExperimentRun',timeline:'TimelineRun',detection:'DetectionRun',claims:'VerificationRun',forensic_tools:'ForensicToolRun'}[bp];
 const mapping={case_id:'Case',user_id:'User',evidence_id:'Evidence',finding_id:'ForensicFinding',claim_id:'Claim',package_id:'InvestigationPackage',import_id:'MeridianPackageImport',device_id:'EdgeDevice',edge_session_id:'EdgeSession',experiment_id:'Experiment',entry_id:'TimelineEntry',event_id:bp==='security'?'SecurityAuditLog':'NormalizedEvent',run_id:runModel,mfai_run_id:'MFAIAnalysisRun'};
 let route=r.rule;
 for(const arg of r.arguments){if(!ids[mapping[arg]])return null;route=route.replace(new RegExp('<(?:[^:>]+:)?'+arg+'>'),ids[mapping[arg]])}
 return route;
}
(async()=>{
 fs.mkdirSync('outputs/closure-a',{recursive:true});
 const browser=await chromium.launch({headless:true,channel:'msedge'});
 const page=await browser.newPage({viewport:{width:1536,height:1024},deviceScaleFactor:1});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(base+'/login');
 await page.locator('[name=username]').fill('admin');
 await page.locator('[name=password]').fill(process.env.MF_DEMO_PASSWORD);
 await Promise.all([page.waitForNavigation(),page.locator('input[type=submit],button[type=submit]').first().click()]);
 if(page.url().includes('/login'))throw Error('Login failed; stopped after one attempt.');
 const results=[],skipped=[],links=[];
 const targets=new Map();
 for(const r of inventory.routes){
  if(!r.methods.includes('GET')||['static','auth.login','main.health'].includes(r.endpoint)||/download|export|\.pdf$|\.html$|\.manifest$|reports.preview|report_(html|json|pdf)/.test(r.endpoint))continue;
  const route=resolve(r);
  if(!route){skipped.push({endpoint:r.endpoint,reason:'No representative record or unknown parameter'});continue}
  if(!targets.has(r.endpoint))targets.set(r.endpoint,route);
 }
 for(const width of [1536,1024,390]){
  await page.setViewportSize({width,height:1024});
  for(const [endpoint,route] of targets){
   if(width!==1536 && !endpoint.startsWith('guidance.') && !['main.index','events.mfai_insights','events.mfai_result','forensic_tools.hub','cases.detail','evidence.detail'].includes(endpoint))continue;
   const response=await page.goto(base+route,{waitUntil:'load'});
   const type=response.headers()['content-type']||'';
   if(!type.includes('text/html')){skipped.push({endpoint,reason:'Non-HTML GET response',status:response.status()});continue}
   const row=await page.evaluate(()=>({header:document.querySelectorAll('.mf-header').length,sidebar:document.querySelectorAll('.mf-sidebar').length,active:document.querySelectorAll('.mf-sidebar [aria-current=page]').length,overflow:document.documentElement.scrollWidth>document.documentElement.clientWidth+1,deadLinks:[...document.querySelectorAll('a')].filter(a=>a.getAttribute('href')==='#').length,theme:document.documentElement.dataset.theme}));
   const issue=response.status()!==200||row.header!==1||row.sidebar!==1||row.active!==1||row.overflow||row.deadLinks;
   results.push({endpoint,route,width,status:response.status(),...row,issue});
   if(issue)console.log('ISSUE '+JSON.stringify(results.at(-1)));
   if(endpoint.startsWith('guidance.')||['events.mfai_result','main.index'].includes(endpoint))await page.screenshot({path:`outputs/closure-a/${endpoint.replaceAll('.','-')}-${width}.png`,fullPage:true});
   if(width===1536 && (endpoint.startsWith('guidance.')||endpoint==='forensic_tools.hub')){
    links.push(...await page.locator('main a[href]').evaluateAll(items=>items.map(a=>a.getAttribute('href')).filter(h=>h.startsWith('/')&&!h.includes('download'))));
   }
  }
  console.log('Rendered route checks complete at '+width);
 }
 const linkChecks=[];
 for(const href of new Set(links)){
  const result=await page.request.get(base+href);
  linkChecks.push({href,status:result.status()});
 }
 await page.setViewportSize({width:1536,height:1024});
 await page.goto(base+'/how-it-works');
 let caseSelector=true;
 const select=page.locator('.guide-case-picker select');
 if(await select.count()){
  const value=await select.inputValue();
  await Promise.all([page.waitForNavigation(),page.locator('.guide-case-picker button').click()]);
  caseSelector=new URL(page.url()).searchParams.get('case_id')===value;
 }
 await page.locator('#dashboard-search').fill('MF-');
 await Promise.all([page.waitForNavigation(),page.locator('#dashboard-search').press('Enter')]);
 const search=page.url().includes('/search?q=MF-');
 await page.goto(base+'/');
 const original=await page.locator('html').getAttribute('data-theme');
 await page.locator('.theme-toggle').click();
 const theme=await page.locator('html').getAttribute('data-theme')!==original;
 await page.locator('.theme-toggle').click();
 await page.setViewportSize({width:390,height:844});
 await page.locator('.mobile-toggle').click();
 const mobileNavigation=await page.locator('.mobile-toggle').getAttribute('aria-expanded')==='true';
 const passed=!errors.length&&!results.some(r=>r.issue)&&linkChecks.every(r=>r.status===200)&&caseSelector&&search&&theme&&mobileNavigation;
 fs.writeFileSync('outputs/closure-a/browser-results.json',JSON.stringify({passed,verified_at:new Date().toISOString(),results,linkChecks,skipped,errors,caseSelector,search,theme,mobileNavigation},null,2));
 console.log(JSON.stringify({passed,visits:results.length,linkChecks:linkChecks.length,issues:results.filter(r=>r.issue),skipped,errors,caseSelector,search,theme,mobileNavigation}));
 await browser.close();
 if(!passed)process.exitCode=1;
})().catch(e=>{console.error(e.message);process.exit(1)});
