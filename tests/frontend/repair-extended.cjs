/* Positive-path secondary controls. Run exclusively through copied-storage QA. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
module.exports=async({page,base,out,results})=>{
 const examples=JSON.parse(fs.readFileSync(path.join(out,'route-examples.json'),'utf8'));
 const inventory=JSON.parse(fs.readFileSync(path.join(out,'route-inventory.json'),'utf8'));
 const endpoint=url=>inventory.find(r=>r.methods.includes('POST')&&new RegExp('^'+r.route.replace(/<int:[^>]+>/g,'[0-9]+').replace(/<(?:path:)?[^>]+>/g,'.+')+'$').test(new URL(url,base).pathname))?.endpoint;
 const go=async url=>{const r=await page.goto(new URL(url,base).href);assert.ok(r.status()<400);};
 const fill=async(name,value)=>page.locator(`[name="${name}"]`).fill(value);
 const submit=async(button,expect)=>{
  const request=await button.evaluate(e=>new URL(e.form.getAttribute('action')||location.href,location.href).href);
  const pending=page.waitForResponse(r=>r.request().method()==='POST'&&r.url()===request);
  await button.click();const response=await pending;await page.waitForLoadState('load');assert.ok(response.status()<400,`POST HTTP ${response.status()}`);
  const flashes=await page.locator('.mono-flash,.flash').allTextContents();
  if(endpoint(request)==='events.mfai_analyze')assert.ok(await page.locator('main a[href*="/mfai/runs/"]').count()||/MFAI|Prediction/.test(await page.locator('main').innerText()),'Analysis result visible');
  assert.equal(await page.locator('.flash-error').count(),0,flashes.join(' '));
  assert.ok(flashes.length||new URL(page.url()).pathname!==new URL(request).pathname||endpoint(request)==='events.mfai_analyze','Expected visible result or redirect');
  if(expect)assert.match(await page.locator('main').innerText(),expect);
  const message=flashes.join(' ');
  const outcome=/generation failed/i.test(message)?'FAILED':/stopped at integrity|Parse this case|no resolved timestamp/i.test(message)?'REFUSED_PRECONDITION':'COMPLETED';
  return {workflowOutcome:outcome,endpoint:endpoint(request),request:new URL(request).pathname,evidence:`Actual CSRF-protected browser POST HTTP ${response.status()}; visible response: ${flashes.join(' ').slice(0,260)||'result page rendered'}`};
 };
 const run=async(control,fn)=>{try{const r=await fn();results.interactions.push({control,status:r?.workflowOutcome==='FAILED'?'FAIL':'PASS',...r});}catch(e){results.interactions.push({control,status:'FAIL',evidence:String(e).split('\n').slice(0,4).join(' ')});}fs.writeFileSync(path.join(out,'extended-results.json'),JSON.stringify(results.interactions,null,2));};
 page.on('dialog',d=>d.accept());
 // A disposable empty case exercises create/edit/status/delete without copied evidence.
 let disposableCase,userUrl,claimUrl;
 await run('Create disposable case',async()=>{await go('/cases/new');await fill('title','Isolated frontend control fixture');await fill('hospital_name','Synthetic UI laboratory');const r=await submit(page.locator('main [type=submit]'));assert.match(new URL(page.url()).pathname,/^\/cases\/\d+$/);disposableCase=new URL(page.url()).pathname;return r;});
 if(disposableCase){
  await run('Edit disposable case',async()=>{await go(disposableCase+'/edit');await fill('title','Isolated frontend control fixture edited');return submit(page.locator('main [type=submit]'));});
  await run('Update disposable case status',async()=>{await go(disposableCase);const f=page.locator('form[action$="/status"]');const select=f.locator('select');const options=await select.locator('option').evaluateAll(es=>es.map(e=>e.value));await select.selectOption(options.at(-1));return submit(f.locator('[type=submit],button').first());});
 }
 await run('Create disposable user',async()=>{await go('/admin/users/new');await fill('username','ui-fixture-'+crypto.randomBytes(4).toString('hex'));await fill('display_name','Synthetic UI fixture');await fill('password',crypto.randomBytes(20).toString('base64')+'aA1!');await page.locator('[name=role]').selectOption('Investigator');const r=await submit(page.locator('main [type=submit]'));assert.match(new URL(page.url()).pathname,/^\/admin\/users\/\d+$/);userUrl=new URL(page.url()).pathname;return r;});
 if(userUrl){
  await run('Edit disposable user',async()=>{await go(userUrl+'/edit');await fill('display_name','Synthetic UI fixture edited');return submit(page.locator('main [type=submit]'));});
  await run('Reset disposable user password',async()=>{await go(userUrl);await fill('new_password',crypto.randomBytes(20).toString('base64')+'aA1!');return submit(page.getByRole('button',{name:'Reset password',exact:true}));});
  for(const action of ['Deactivate','Activate'])await run(action+' disposable user',async()=>{await go(userUrl);return submit(page.getByRole('button',{name:action,exact:true}));});
  if(disposableCase){
   await run('Assign disposable user to disposable case',async()=>{await go('/admin'+disposableCase+'/assignments');await page.locator('[name=user_id]').selectOption(userUrl.split('/').at(-1));return submit(page.locator('main form [type=submit]').first());});
   await run('Remove disposable user assignment',async()=>{await go('/admin'+disposableCase+'/assignments');return submit(page.locator('tr').filter({hasText:'Synthetic UI fixture edited'}).getByRole('button',{name:'Remove'}));});
  }
 }
 const caseExample=examples.find(r=>r.endpoint==='cases.detail')?.url;
 if(caseExample){
  await run('Create isolated investigative claim',async()=>{await go(caseExample+'/claims/new');await fill('claim_text','Synthetic UI verification claim; no factual conclusion is asserted.');await fill('submitted_by','Isolated browser verification');const r=await submit(page.locator('main [type=submit]'));assert.match(new URL(page.url()).pathname,/^\/claims\/\d+$/);claimUrl=new URL(page.url()).pathname;return r;});
  if(claimUrl){
   await run('Edit isolated investigative claim',async()=>{await go(claimUrl+'/edit');await fill('claim_source','Isolated UI test fixture');return submit(page.locator('main [type=submit]'));});
   await run('Verify isolated investigative claim',async()=>{await go(claimUrl);return submit(page.getByRole('button',{name:'Verify Claim',exact:true}));});
  }
 }
 // Existing copied records: explicit manual notes remain identified as test notes.
 const selected=new Set(['investigation.forensic_pipeline','detection.run','timeline.build','investigation.connected_review','events.parse_evidence','evidence.edit','events.mfai_analyze','events.mfai_batch','events.mfai_review','events.mfai_reanalyze','timeline.bookmark','timeline.importance','timeline.note','detection.bookmark','detection.status','detection.note','detection.conclusion','claims.review','reports.create']);
 const previous=JSON.parse(fs.readFileSync(path.resolve('outputs/frontend-repair-20261019/after/application-audit.json'),'utf8'));
 const jobs=new Map();
 for(const c of previous.controls){if(!(c.htmlType==='submit'||c.tag==='BUTTON')||c.method!=='POST'||!c.formAction)continue;const e=endpoint(c.formAction);if(selected.has(e)&&!jobs.has(e))jobs.set(e,c);}
 for(const [e,c]of jobs)await run('Secondary workflow: '+e,async()=>{
  await go(e==='reports.create'&&disposableCase?disposableCase+'/reports/new':c.page);const f=page.locator('form').filter({has:page.locator(`button,input[type=submit]`)});let target;
  for(const form of await f.all()){const action=await form.evaluate(f=>new URL(f.getAttribute('action')||location.href,location.href).pathname);if(endpoint(action)===e){target=form;break;}}
  assert.ok(target,'Form present');
  for(const input of await target.locator('input:not([type=hidden]):not([type=submit]),textarea').all()){
   const m=await input.evaluate(e=>({name:e.name,type:e.type,required:e.required,value:e.value}));
   if(['text','textarea'].includes(m.type)&&(!m.value||/note|conclusion|reviewed_by|prepared_by/.test(m.name)))await input.fill('Isolated browser verification fixture; no evidentiary conclusion.');
  }
  if(e==='events.mfai_review')await target.locator('[name=review_state]').selectOption('INCONCLUSIVE');
  if(e==='investigation.connected_review')await target.locator('[name=human_review_state]').selectOption({label:'Inconclusive'}).catch(()=>{});
  return submit(target.locator('button,input[type=submit]').first());
 });
 const replay=examples.find(r=>r.endpoint==='research.replay');
 if(replay)for(const action of ['reset','start','pause','resume','stop'])await run('Synthetic replay '+action,async()=>{await go(replay.url);await page.locator('[name=action]').selectOption(action);return submit(page.locator('main [type=submit]'));});
 await run('Create unrun synthetic experiment',async()=>{await go('/research/experiments/new');await fill('name','Isolated frontend configuration fixture');await page.locator('[name=evaluate_ai]').uncheck();const r=await submit(page.locator('main [type=submit]'));assert.match(await page.locator('main').innerText(),/Not Yet Measured/);return r;});
 await run('Enter presentation mode',async()=>{await go('/focus');const r=await submit(page.getByRole('button',{name:'Enter Focus Mode'}));assert.match(await page.locator('main').innerText(),/Focus Mode|MedForensics/);return r;});
 if(claimUrl)await run('Delete isolated investigative claim',async()=>{await go(claimUrl);return submit(page.getByRole('button',{name:'Delete Claim',exact:true}));});
 if(disposableCase)await run('Delete disposable empty case',async()=>{await go(disposableCase);return submit(page.locator('form[action$="/delete"] [type=submit]'));});
 await run('Change isolated verification account password',async()=>{await go('/account/change-password');await fill('current_password',process.env.MF_UI_PASSWORD);const password=crypto.randomBytes(20).toString('base64')+'aA1!';await fill('new_password',password);await fill('confirm_password',password);return submit(page.locator('main [type=submit]'));});
 console.log(JSON.stringify(results.interactions,null,2));
};
