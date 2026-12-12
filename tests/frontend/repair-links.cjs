const assert=require('node:assert/strict');const fs=require('node:fs');const path=require('node:path');
module.exports=async({page,base,out,results})=>{
 const audit=JSON.parse(fs.readFileSync(path.resolve('outputs/frontend-repair-20261019',process.argv.includes('--final')?'final':'after','application-audit.json'),'utf8'));
 const links=new Set();
 for(const c of audit.controls){if(c.tag!=='A'||!c.href||c.href.startsWith('#'))continue;try{const u=new URL(c.href,new URL(c.page,base));if(u.origin===base&&!/logout/.test(u.pathname))links.add(u.pathname+u.search);}catch{}}
 results.linkChecks=[];
 const all=[...links];
 for(let i=0;i<all.length;i+=4)await Promise.all(all.slice(i,i+4).map(async url=>{try{const r=await page.request.get(base+url,{timeout:20000});results.linkChecks.push({url,status:r.status(),contentType:r.headers()['content-type'],result:r.ok()?'PASS':'FAIL'});}catch(e){results.linkChecks.push({url,result:'FAIL',error:String(e).split('\n')[0]});}}));
 await page.goto(base+'/');const before=await page.locator('main').evaluate(e=>e.scrollTop);await page.keyboard.press('PageDown');assert.ok(await page.locator('main').evaluate(e=>e.scrollTop)>before);results.interactions.push({control:'Keyboard PageDown scrolls the content region',status:'PASS'});
 await page.getByRole('link',{name:'Skip to main content',exact:true}).focus();await page.keyboard.press('Enter');assert.equal(await page.evaluate(()=>document.activeElement.id),'main-content');results.interactions.push({control:'Skip link focuses main content',status:'PASS'});
 for(const [name,id]of [['Autopsy','autopsy'],['Volatility 3','volatility3'],['TShark','tshark'],['Wireshark','wireshark'],['YARA','yara'],['ExifTool','exiftool']]){
  await page.goto(base+'/forensic-tools');await page.getByRole('link',{name:'Use '+name,exact:true}).click();await page.locator('main a[href*="/tools"]').first().click();assert.equal(await page.locator('[name=tool_id]').inputValue(),id);results.interactions.push({control:'Use '+name+' routes through case selection',status:'PASS',evidence:'Correct tool is selected in the existing case-scoped workflow'});
 }
 await page.goto(base+'/forensic-tools');await page.locator('.tool-section').scrollIntoViewIfNeeded();await page.screenshot({path:path.join(out,'all-six-tools.png')});
 await page.goto(base+'/account');await page.waitForFunction(()=>!document.querySelector('[data-account-connector-status]').textContent.includes('Checking'));const status=await page.locator('[data-account-connector-status]').innerText();assert.ok((await page.locator('[data-account-connector-message]').innerText()).includes('Authentication'));results.interactions.push({control:'Settings connector explanation matches the actual state',status:'PASS',evidence:status});
 await page.route('**/investigations/meridian-status',r=>r.abort('failed'));await page.goto(base+'/investigations/start');await page.waitForFunction(()=>document.querySelector('#meridian-health').getAttribute('aria-busy')==='false');assert.equal(await page.locator('#meridian-service').innerText(),'UNKNOWN');assert.match(await page.locator('#meridian-state').innerText(),/UNAVAILABLE/);assert.equal(await page.locator('.loading').count(),0);results.interactions.push({control:'Status API network failure',status:'PASS',evidence:'UNKNOWN service, UNAVAILABLE status and settled loading state; browser-only failure injection'});await page.unroute('**/investigations/meridian-status');
 await page.goto(base+'/research/replay/7');const r=await page.request.post(base+'/research/replay/7',{form:{}});assert.equal(r.status(),400);results.interactions.push({control:'Research replay security boundary',status:'PASS',evidence:'Actual page renders and missing-CSRF POST is rejected',endpoint:'research.replay',securityOnly:true});
 fs.writeFileSync(path.join(out,'link-checks.json'),JSON.stringify(results.linkChecks,null,2));
 fs.writeFileSync(path.join(out,'interaction-checks.json'),JSON.stringify(results.interactions,null,2));
 console.log(JSON.stringify({links:results.linkChecks.length,failures:results.linkChecks.filter(r=>r.result==='FAIL'),interactions:results.interactions},null,2));
 assert.deepEqual(results.linkChecks.filter(r=>r.result==='FAIL'),[]);
};
