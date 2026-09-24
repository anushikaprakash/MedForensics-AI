const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const fs=require('node:fs');
const inventory=JSON.parse(fs.readFileSync('outputs/unified-ui/inventory.json','utf8'));
const ids=inventory.representative_ids;
const selectedShots=new Set(['main.index','cases.list_cases','evidence.list_evidence','detection.findings','security.status','auth.account','admin.readiness']);
function resolve(r){
 const bp=r.endpoint.split('.')[0];
 const runModel={ai_assistant:'AIAnalysisRun',reports:'ReportGenerationRun',research:'ExperimentRun',timeline:'TimelineRun',detection:'DetectionRun',claims:'VerificationRun'}[bp];
 const mapping={case_id:'Case',user_id:'User',evidence_id:'Evidence',finding_id:'ForensicFinding',claim_id:'Claim',package_id:'InvestigationPackage',import_id:'MeridianPackageImport',device_id:'EdgeDevice',edge_session_id:'EdgeSession',experiment_id:'Experiment',entry_id:'TimelineEntry',event_id:bp==='security'?'SecurityAuditLog':'NormalizedEvent',run_id:runModel};
 let route=r.rule;
 for(const arg of r.arguments){if(!ids[mapping[arg]])return null;route=route.replace(new RegExp('<(?:[^:>]+:)?'+arg+'>'),ids[mapping[arg]])}
 return route;
}
(async()=>{
 const browser=await chromium.launch({headless:true,channel:'msedge'});
 const page=await browser.newPage({viewport:{width:1536,height:1024},deviceScaleFactor:1});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:5077/login');
 await page.locator('[name=username]').fill('admin');
 await page.locator('[name=password]').fill(process.env.MF_DEMO_PASSWORD);
 await Promise.all([page.waitForNavigation(),page.locator('input[type=submit],button[type=submit]').first().click()]);
 if(page.url().includes('login'))throw Error('Login failed; stopped after one attempt.');
 const results=[],skipped=[];
 for(const width of [1536,1440,1366]){
 await page.setViewportSize({width,height:1024});
 const seen=new Set();
 for(const r of inventory.routes){
 if(!r.methods.includes('GET')||r.endpoint==='static'||r.endpoint==='auth.login'||r.endpoint==='main.health'||/download|export|report_(html|json|pdf)|reports.preview/.test(r.endpoint)||r.rule.includes('/download/'))continue;
 const route=resolve(r);if(!route){if(width===1536)skipped.push({endpoint:r.endpoint,reason:'No corresponding stored record'});continue}
 if(seen.has(r.endpoint))continue;seen.add(r.endpoint);
 const response=await page.goto('http://127.0.0.1:5077'+route,{waitUntil:'load'});
 const row=await page.evaluate(()=>({header:document.querySelectorAll('.mf-header').length,sidebar:document.querySelectorAll('.mf-sidebar').length,oldNav:!!document.querySelector('.main-nav,.site-header,.brand-mark'),active:[...document.querySelectorAll('.mf-sidebar [aria-current=page]')].map(x=>x.textContent.trim()),scrollWidth:document.documentElement.scrollWidth,clientWidth:document.documentElement.clientWidth,content:document.querySelector('main')?.innerText.length||0}));
 results.push({endpoint:r.endpoint,route,width,status:response.status(),...row});
 if(response.status()!==200||row.oldNav||row.header!==1||row.sidebar!==1||row.scrollWidth>row.clientWidth+1||row.active.length!==1)console.log('ISSUE '+JSON.stringify(results.at(-1)));
 if(selectedShots.has(r.endpoint))await page.screenshot({path:'outputs/unified-ui/'+r.endpoint.replaceAll('.','-')+'-'+width+'.png',fullPage:true});
 }
 console.log('Completed route sweep at '+width);
 }
 await page.goto('http://127.0.0.1:5077/cases');
 await page.locator('[name=search]').fill('Synthetic');
 await Promise.all([page.waitForNavigation(),page.locator('button[type=submit]').filter({hasText:'Apply'}).click()]);
 const caseFilter=page.url().includes('search=Synthetic');
 await page.locator('#dashboard-search').fill('MF-');
 await Promise.all([page.waitForNavigation(),page.locator('#dashboard-search').press('Enter')]);
 const search=page.url().includes('/search?q=MF-');
 const originalTheme=await page.locator('html').getAttribute('data-theme');
 await page.locator('.theme-toggle').click();
 const theme=await page.locator('html').getAttribute('data-theme')!==originalTheme;
 const result={results,skipped,errors,caseFilter,search,theme};
 fs.writeFileSync('outputs/unified-ui/browser-results.json',JSON.stringify(result,null,2));
 console.log(JSON.stringify({visits:results.length,skipped,errors,caseFilter,search,theme}));
 await browser.close();
})().catch(e=>{console.error(e.message);process.exit(1)});
