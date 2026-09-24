// Local browser checks. Supply credentials through environment, never output them.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
const path = require('node:path');
(async () => {
 const browser = await chromium.launch({headless:true, channel:'msedge'});
 const page = await browser.newPage({viewport:{width:1536,height:1024},deviceScaleFactor:1});
 const errors=[];
 page.on('pageerror', e=>errors.push(e.message));
 if(process.env.MF_READONLY_PREVIEW){
 await page.route('http://127.0.0.1:5077/',route=>route.fulfill({contentType:'text/html',body:fs.readFileSync('outputs/dashboard-reconstruction/preview.html','utf8')}));
 }else{
 await page.goto('http://127.0.0.1:5077/login');
 await page.locator('input[name=username]').fill(process.env.MF_DEMO_USERNAME || 'admin');
 await page.locator('input[name=password]').fill(process.env.MF_DEMO_PASSWORD);
 await Promise.all([page.waitForNavigation(),page.locator('input[type=submit],button[type=submit]').first().click()]);
 if (page.url().includes('login')) throw new Error('Login failed; no repeated attempts made.');
 }
 await page.goto('http://127.0.0.1:5077/');
 await page.waitForLoadState('networkidle');
 const out=path.resolve('outputs/dashboard-reconstruction'); fs.mkdirSync(out,{recursive:true});
 const pass=process.env.MF_VISUAL_PASS || '01';
 await page.screenshot({path:path.join(out,`desktop-${pass}.png`),fullPage:true});
 const geometry=await page.evaluate(()=>{
 const selectors=['.mf-sidebar','.mf-header','.mf-search','.mf-hero','.hero-copy','.hero-copy h1','.investigation-button','.heart-art','.mf-rail','.threat-monitor','.system-health','.forensic-activity','.mf-metrics','.mf-metric','.recent-cases','.mf-footer'];
 const regions={}; for(const selector of selectors) regions[selector]=Array.from(document.querySelectorAll(selector)).map(el=>{const r=el.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}});
 return {regions,scrollWidth:document.documentElement.scrollWidth,viewport:innerWidth,scrollHeight:document.documentElement.scrollHeight};
 });
 console.log(JSON.stringify({pass,geometry,errors},null,2));
 fs.writeFileSync(path.join(out,`geometry-${pass}.json`),JSON.stringify({pass,geometry,errors},null,2));
 if(process.env.MF_CHECK_RESPONSIVE){
 for(const width of [1280,1024,390]){await page.setViewportSize({width,height:1024});await page.screenshot({path:path.join(out,`width-${width}.png`),fullPage:true});const sw=await page.evaluate(()=>document.documentElement.scrollWidth);console.log(JSON.stringify({width,scrollWidth:sw}));if(sw>width+1)throw new Error('Horizontal overflow at '+width);}
 await page.setViewportSize({width:1536,height:1024});
 const originalTheme=await page.locator('html').getAttribute('data-theme');
 await page.locator('.theme-toggle').click(); if(await page.locator('html').getAttribute('data-theme')===originalTheme)throw new Error('Theme control failed');
 await page.locator('.theme-toggle').click();
 await page.locator('.account-menu summary').click();if(!(await page.locator('.account-menu').getAttribute('open')!==null))throw new Error('Account menu failed');
 await page.keyboard.press('Escape');
 if(!process.env.MF_READONLY_PREVIEW){await page.locator('#dashboard-search').fill('MF-');await Promise.all([page.waitForNavigation(),page.locator('#dashboard-search').press('Enter')]);if(!page.url().includes('/search?q=MF-'))throw new Error('Search failed');}
 console.log('Responsive, theme, account menu, Escape checks passed. Search navigation requires an authenticated browser session.');
 }
 await browser.close();
})().catch(e=>{console.error(e.message);process.exit(1)});
