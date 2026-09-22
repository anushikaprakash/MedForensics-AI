const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const fs=require('node:fs');
(async()=>{
 const browser=await chromium.launch({headless:true,channel:'msedge'});
 try {
 const page=await browser.newPage({viewport:{width:1536,height:1024}});
 await page.goto('http://127.0.0.1:5077/login');
 await page.locator('[name=username]').fill('admin');
 await page.locator('[name=password]').fill(process.env.MF_DEMO_PASSWORD);
 await Promise.all([page.waitForNavigation(),page.locator('input[type=submit],button[type=submit]').first().click()]);
 if(page.url().includes('login'))throw Error('Login failed; no retry.');
 const links=await page.locator('.sidebar-nav a').evaluateAll(xs=>xs.map(x=>({label:x.textContent.trim(),href:x.getAttribute('href')})));
 const results=[];
 fs.mkdirSync('outputs/sidebar-migration',{recursive:true});
 for(const width of [1536,1440,1366]){
 await page.setViewportSize({width,height:1024});
 for(const link of links){
 const response=await page.goto('http://127.0.0.1:5077'+link.href);
 const result=await page.evaluate(()=>{
 const sidebar=document.querySelector('.mf-sidebar'), nav=document.querySelector('.sidebar-nav');
 return {active:[...sidebar.querySelectorAll('[aria-current=page]')].map(x=>x.textContent.trim()),
 overflow:document.documentElement.scrollWidth>innerWidth,sidebarOverflow:nav.scrollWidth>nav.clientWidth,
 contentLeft:document.querySelector('main').getBoundingClientRect().left,
 sidebarRight:sidebar.getBoundingClientRect().right,oldNav:!!document.querySelector('.main-nav,.site-header'),
 scrollable:nav.scrollHeight>nav.clientHeight,
 clippedLabels:[...nav.querySelectorAll('a span')].filter(x=>x.getBoundingClientRect().right>nav.getBoundingClientRect().right-5).map(x=>x.textContent)};
 });
 results.push({...link,width,status:response.status(),...result});
 if(link.label==='Command Center'||link.label==='Readiness')await page.screenshot({path:'outputs/sidebar-migration/'+link.label.replaceAll(' ','-')+'-'+width+'.png'});
 }
 }
 await page.locator('.sidebar-nav').evaluate(x=>x.scrollTop=x.scrollHeight);
 await page.screenshot({path:'outputs/sidebar-migration/sidebar-bottom.png'});
 const footerVisible=await page.locator('.sidebar-footer').evaluate(x=>x.getBoundingClientRect().bottom<=innerHeight);
 await page.locator('.sidebar-footer form[action="/presentation-mode"] button').click();
 await page.waitForLoadState();
 const present=await page.locator('body').evaluate(x=>x.classList.contains('presentation-mode'));
 await page.locator('.sidebar-footer button').filter({hasText:'Exit Presentation'}).click();
 await page.waitForLoadState();
 await page.setViewportSize({width:390,height:844});
 await page.goto('http://127.0.0.1:5077/cases');
 await page.locator('.mobile-toggle').click();
 const mobile=await page.evaluate(()=>({open:document.querySelector('.mf-sidebar').classList.contains('is-open'),overflow:document.documentElement.scrollWidth>innerWidth,wide:[...document.querySelectorAll('body *')].filter(x=>x.getBoundingClientRect().right>innerWidth+1).map(x=>({tag:x.tagName,cls:x.className,right:x.getBoundingClientRect().right})).slice(0,15)}));
 await page.screenshot({path:'outputs/sidebar-migration/mobile.png'});
 await page.locator('.sidebar-footer button').filter({hasText:'Sign out'}).click();
 await page.waitForLoadState();
 const logout=page.url().includes('login');
 const failures=results.filter(r=>r.status!==200||r.active.length!==1||r.active[0]!==r.label||r.overflow||r.sidebarOverflow||r.oldNav||r.contentLeft<r.sidebarRight||r.clippedLabels.length);
 fs.writeFileSync('outputs/sidebar-migration/results.json',JSON.stringify({results,footerVisible,present,mobile,logout,failures},null,2));
 console.log(JSON.stringify({visits:results.length,footerVisible,present,mobile,logout,failures}));
 if(failures.length||!present||!logout||mobile.overflow)process.exitCode=1;
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
