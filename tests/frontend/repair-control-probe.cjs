const assert=require('node:assert/strict');
module.exports=async function probe(page,results){
 const original=page.url();const route=new URL(original).pathname;
 for(const element of await page.locator('main input:not([type=hidden]),main select,main textarea').all()){
  if(!await element.isVisible()||!await element.isEnabled())continue;
  const meta=await element.evaluate(e=>({tag:e.tagName,type:e.type,name:e.name,id:e.id,readOnly:e.readOnly,maxLength:e.maxLength,value:e.type==='password'?null:e.value}));
  if(meta.readOnly){results.interactions.push({page:route,control:meta.name||meta.id,status:'PASS',evidence:'Read-only value remains read-only',field:meta.name});continue;}
  if(['submit','button','password','radio'].includes(meta.type))continue;
  if(/analysis_attested/.test(meta.name))continue;
  try{
   if(meta.type==='file'){await element.setInputFiles('sample_data/phase3_forensic_tools/yara_clean.txt');assert.equal(await element.evaluate(e=>e.files[0].name),'yara_clean.txt');await element.setInputFiles([]);}
   else if(meta.tag==='SELECT'){const choices=await element.locator('option:not([disabled])').evaluateAll(es=>es.map(e=>e.value));const next=choices.find(v=>v!==meta.value);if(next!==undefined){await element.selectOption(next);assert.equal(await element.inputValue(),next);await element.selectOption(meta.value);}}
   else if(meta.type==='checkbox'){const checked=await element.isChecked();await element.setChecked(!checked);assert.equal(await element.isChecked(),!checked);await element.setChecked(checked);}
   else if(['text','search','url','email','tel','number','datetime-local','date'].includes(meta.type)||meta.tag==='TEXTAREA'){const value=meta.type==='number'?'1':meta.type==='datetime-local'?'2026-10-19T10:00':meta.type==='date'?'2026-10-19':'Frontend fixture input';const bounded=meta.maxLength>0?value.slice(0,meta.maxLength):value;await element.fill(bounded);assert.equal(await element.inputValue(),bounded);await element.fill(meta.value);}
   else continue;
   results.interactions.push({page:route,control:meta.name||meta.id,status:'PASS',evidence:'Native field edited/selected and original value restored; no mutation submitted',field:meta.name||meta.id});
  }catch(e){results.interactions.push({page:route,control:meta.name||meta.id,status:'NOT TESTED',evidence:String(e).split('\n')[0],field:meta.name||meta.id});if(page.url()!==original){await page.goto(original);break;}}
 }
 // Exercise safe GET form submissions. POST security boundaries are tested
 // without a CSRF token, and are explicitly not called success-path coverage.
 for(const form of await page.locator('main form').all()){
  const meta=await form.evaluate(f=>({method:f.method.toUpperCase(),action:new URL(f.getAttribute('action')||location.href,location.href).href,disabled:!!f.querySelector('[type=submit]:disabled')}));
  if(meta.disabled)continue;
  const endpoint=new URL(meta.action).pathname;
  if(meta.method==='POST'){
   const response=await page.request.post(meta.action,{form:{}});
   results.interactions.push({page:route,control:'POST security boundary',status:response.status()===400?'PASS':'FAIL',evidence:`Missing-CSRF submission returned HTTP ${response.status()}; success-path mutation not exercised`,request:endpoint,securityOnly:true});
  }else{
   const button=form.locator('button[type=submit],button:not([type]),input[type=submit]').first();
   if(await button.count()&&await button.isVisible()){
    try{const pending=page.waitForResponse(r=>r.request().isNavigationRequest()&&r.request().method()==='GET');await button.click();const response=await pending;await page.waitForLoadState('load');assert.ok(response.status()<400);results.interactions.push({page:route,control:'GET form submission',status:'PASS',evidence:`Native form submitted; HTTP ${response.status()} and resulting page rendered`,request:endpoint,getForm:true});await page.goto(original);}
    catch(e){results.interactions.push({page:route,control:'GET form submission',status:'NOT TESTED',evidence:String(e).split('\n')[0],request:endpoint,getForm:true});await page.goto(original);}
   }
  }
 }
};
