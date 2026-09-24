/* Read-only, authenticated browser audit of the final research build. */
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const fs=require('node:fs');
const inventory=JSON.parse(fs.readFileSync('outputs/unified-ui/inventory.json','utf8'));
const ids=inventory.representative_ids;
const base=process.env.MF_BASE_URL||'http://127.0.0.1:5077';
const username=process.env.MF_DEMO_USERNAME||'admin';

function resolve(r){
  const bp=r.endpoint.split('.')[0];
  const runModel={ai_assistant:'AIAnalysisRun',reports:'ReportGenerationRun',research:'ExperimentRun',timeline:'TimelineRun',detection:'DetectionRun',claims:'VerificationRun',forensic_tools:'ForensicToolRun'}[bp];
  const mapping={case_id:'Case',user_id:'User',evidence_id:'Evidence',finding_id:'ForensicFinding',claim_id:'Claim',package_id:'InvestigationPackage',import_id:'MeridianPackageImport',device_id:'EdgeDevice',edge_session_id:'EdgeSession',experiment_id:'Experiment',entry_id:'TimelineEntry',event_id:bp==='security'?'SecurityAuditLog':'NormalizedEvent',run_id:runModel,mfai_run_id:'MFAIAnalysisRun',incident_id:'IncidentCandidate'};
  let route=r.rule;
  for(const arg of r.arguments){
    if(!ids[mapping[arg]])return null;
    route=route.replace(new RegExp('<(?:[^:>]+:)?'+arg+'>'),ids[mapping[arg]]);
  }
  return route;
}

(async()=>{
  fs.mkdirSync('outputs/final-acceptance',{recursive:true});
  if(!process.env.MF_DEMO_PASSWORD)throw Error('MF_DEMO_PASSWORD is required.');
  const browser=await chromium.launch({headless:true,channel:'msedge'});
  const page=await browser.newPage({viewport:{width:1536,height:1024},deviceScaleFactor:1});
  const errors=[]; page.on('pageerror',e=>errors.push(e.message));
  await page.goto(base+'/login');
  await page.locator('[name=username]').fill(username);
  await page.locator('[name=password]').fill(process.env.MF_DEMO_PASSWORD);
  await Promise.all([page.waitForNavigation(),page.locator('input[type=submit],button[type=submit]').first().click()]);
  if(page.url().includes('/login'))throw Error('Login failed; stopped after one attempt.');

  const results=[],skipped=[],links=[];
  const targets=new Map();
  for(const r of inventory.routes){
    if(!r.methods.includes('GET')||['static','auth.login','main.health'].includes(r.endpoint)||/download|export|\.pdf$|\.html$|\.manifest$|reports.preview|report_(html|json|pdf)/.test(r.endpoint))continue;
    const route=resolve(r);
    if(!route){skipped.push({endpoint:r.endpoint,reason:'No representative record or unknown parameter'});continue;}
    if(!targets.has(r.endpoint))targets.set(r.endpoint,route);
  }
  for(const width of [1536,1024,390]){
    await page.setViewportSize({width,height:1024});
    for(const [endpoint,route] of targets){
      if(width!==1536&&!endpoint.startsWith('guidance.')&&!['main.index','events.mfai_insights','events.mfai_result','forensic_tools.hub','cases.detail','evidence.detail','monitoring.live','monitoring.incidents','monitoring.incident_detail'].includes(endpoint))continue;
      const response=await page.goto(base+route,{waitUntil:'load'});
      const type=response.headers()['content-type']||'';
      if(!type.includes('text/html')){skipped.push({endpoint,reason:'Non-HTML GET response',status:response.status()});continue;}
      const row=await page.evaluate(()=>({header:document.querySelectorAll('.mf-header').length,sidebar:document.querySelectorAll('.mf-sidebar').length,active:document.querySelectorAll('.mf-sidebar [aria-current=page]').length,overflow:document.documentElement.scrollWidth>document.documentElement.clientWidth+1,deadLinks:[...document.querySelectorAll('a')].filter(a=>a.getAttribute('href')==='#').length,theme:document.documentElement.dataset.theme}));
      const issue=response.status()!==200||row.header!==1||row.sidebar!==1||row.active!==1||row.overflow||row.deadLinks;
      results.push({endpoint,route,width,status:response.status(),...row,issue});
      if(issue)console.log('ISSUE '+JSON.stringify(results.at(-1)));
      if(width===1536&&(endpoint.startsWith('guidance.')||['main.index','monitoring.live','monitoring.incidents','monitoring.incident_detail'].includes(endpoint))){
        await page.screenshot({path:`outputs/final-acceptance/${endpoint.replaceAll('.','-')}.png`,fullPage:true});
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
  await page.goto(base+'/monitoring/live');
  const liveVisible=(await page.locator('body').innerText()).includes('Live Monitoring');
  await page.goto(base+'/monitoring/incidents');
  const incidentsVisible=(await page.locator('body').innerText()).includes('Incident');
  let incidentCaseWorkflow=null;
  const benignIncidentChecks=[];
  for(const rawId of (process.env.MF_ACCEPTANCE_BENIGN_IDS||'').split(',').map(value=>value.trim()).filter(Boolean)){
    const incidentPath='/monitoring/incidents/'+rawId;
    await page.goto(base+incidentPath);
    const benign=page.getByRole('button',{name:'Mark Benign'});
    if(await benign.count()){
      await Promise.all([page.waitForNavigation(),benign.click()]);
      benignIncidentChecks.push({incidentPath,marked:true,statusVisible:(await page.locator('body').innerText()).includes('Benign')});
    }else{
      benignIncidentChecks.push({incidentPath,marked:false,statusVisible:(await page.locator('body').innerText()).includes('Benign')});
    }
  }
  if(process.env.MF_ACCEPTANCE_INCIDENT_ID){
    const incidentPath='/monitoring/incidents/'+process.env.MF_ACCEPTANCE_INCIDENT_ID;
    await page.goto(base+incidentPath);
    const create=page.getByRole('button',{name:'Create Case & Preserve Evidence'});
    if(await create.count()){
      await Promise.all([page.waitForNavigation(),create.click()]);
      const body=await page.locator('body').innerText();
      incidentCaseWorkflow={incidentPath,resultUrl:page.url(),created:page.url().includes('/cases/'),originVisible:body.includes('Incident')};
    }else{
      incidentCaseWorkflow={incidentPath,resultUrl:page.url(),created:false,reason:'Create Case action was not available'};
    }
  }
  const mfaiChecks=[];
  const mfaiPath='outputs/final-acceptance/mfai-ui.json';
  if(fs.existsSync(mfaiPath)){
    const mfaiAcceptance=JSON.parse(fs.readFileSync(mfaiPath,'utf8'));
    const reviewStates=['SUPPORTED','NOT_SUPPORTED','INCONCLUSIVE'];
    for(let index=0;index<mfaiAcceptance.results.length;index++){
      const item=mfaiAcceptance.results[index];
      await page.goto(base+'/mfai/runs/'+item.run_id);
      const body=await page.locator('body').innerText();
      const scoreCount=await page.locator('[data-mfai-score]').count();
      const visible=body.includes(item.prediction)&&body.includes(item.model_hash)&&body.includes(item.source_evidence)&&scoreCount===7;
      let reviewed=null;
      if(process.env.MF_ACCEPTANCE_REVIEW==='1'&&index<reviewStates.length){
        await page.locator('[name=review_state]').selectOption(reviewStates[index]);
        await page.locator('[name=review_note]').fill('Final synthetic acceptance review through the authenticated UI.');
        await Promise.all([page.waitForNavigation(),page.getByRole('button',{name:'Save review'}).click()]);
        reviewed=reviewStates[index];
      }
      mfaiChecks.push({runId:item.run_id,prediction:item.prediction,scoreCount,visible,reviewed});
    }
  }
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
  const workflowPassed=incidentCaseWorkflow?.created===true;
  const reviewSet=new Set(mfaiChecks.map(row=>row.reviewed).filter(Boolean));
  const mfaiPassed=mfaiChecks.length===7&&mfaiChecks.every(row=>row.visible&&row.scoreCount===7)&&['SUPPORTED','NOT_SUPPORTED','INCONCLUSIVE'].every(value=>reviewSet.has(value));
  const benignPassed=benignIncidentChecks.every(row=>row.statusVisible);
  const passed=!errors.length&&!results.some(r=>r.issue)&&linkChecks.every(r=>r.status===200)&&caseSelector&&search&&theme&&mobileNavigation&&liveVisible&&incidentsVisible&&workflowPassed&&mfaiPassed&&benignPassed;
  const report={passed,verified_at:new Date().toISOString(),results,linkChecks,skipped,errors,caseSelector,search,theme,mobileNavigation,liveVisible,incidentsVisible,incidentCaseWorkflow,benignIncidentChecks,mfaiChecks};
  fs.writeFileSync('outputs/final-acceptance/browser-results.json',JSON.stringify(report,null,2));
  console.log(JSON.stringify({passed,visits:results.length,linkChecks:linkChecks.length,issues:results.filter(r=>r.issue),skipped,errors,caseSelector,search,theme,mobileNavigation,liveVisible,incidentsVisible,incidentCaseWorkflow,benignIncidentChecks,mfaiChecks}));
  await browser.close();
  if(!passed)process.exitCode=1;
})().catch(e=>{console.error(e.message);process.exit(1)});
