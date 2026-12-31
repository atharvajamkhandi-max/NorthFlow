// Uses the workspace's existing Playwright Core installation and local Chromium.
const {chromium}=require("playwright-core"),assert=require("node:assert/strict"),path=require("node:path");
(async()=>{
const analysis=process.argv[3]==="analysis",q3=analysis||process.argv[3]==="q3",q2=q3||process.argv[3]==="q2";
const root=process.env.NORTHFLOW_REPLAY_DIR;
const browser=await chromium.launch({executablePath:process.env.CHROME_BIN});
try{
for(const width of [1440,390]){
 const p=await browser.newPage({viewport:{width,height:width>900?940:844}});
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.setDefaultTimeout(9000);
 let flag='valid';
 await p.route('**/*',async route=>{
  const url=route.request().url();
  if(!url.startsWith('http://127.0.0.1:'))return route.abort();
  if(url.endsWith(q2?'q2.json':'opportunities.json')){
   if(flag==='missing')return route.fulfill({status:404,body:''});
   if(flag==='stale')return route.fulfill({status:200,json:{day:'2001-01-01'}});
  }
  return route.continue();
 });
 const click=txt=>p.getByText(txt,{exact:true}).first().click();
 const url=process.argv[2];
 const start=Date.now();
 await p.goto(url);
 await p.locator('.moodstats').waitFor();
 const ready=Date.now();
 if(q3)await p.locator('.q3fresh').filter({hasText:'NF-Q2'}).waitFor();
 if(analysis){
   await p.getByText(/Analysis only · Unadjusted/).waitFor();
   await click('Sector participation →');
   await p.getByText(/Market coverage ·/).waitFor();
   assert.equal(await p.locator('.qrow').count(),0);
   assert.ok(await p.locator('.quant progress').count()>3);
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow '+width);
   const feed=await p.request.get(url+'data/q2.json').then(r=>r.json());
   const market=await p.request.get(url+'data/market.json').then(r=>r.json());
   assert.equal(feed.mode,'analysis');
   assert.equal(feed.picks.length+feed.history.length,0);
   assert.equal(market.tomorrow,null);
   assert.deepEqual(market.tracking,{});
   assert.ok(market.rows.every(r=>!r.final_action));
   await p.screenshot({path:path.resolve(root,'bridge-'+width+'.png')});
   await p.locator('.quant progress').first().locator('..').click();
   assert.deepEqual(errors,[]);
   await p.close();
   console.log('Analysis only passed',width);
   continue;
 }
 await click('Explore opportunities →');
 await p.locator('.qrow').first().waitFor();
 const seen=Date.now();
 console.log(width,'mood ms',ready-start,'panel ms',seen-ready);
 await p.evaluate(()=>window.scrollTo(0,0));
 await p.screenshot({path:path.resolve(root,q3?'q3-'+width+'.png':q2?'q2-'+width+'.png':'quant-'+width+'.png'),fullPage:true});
 const fits=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow '+width);
 await fits();
 assert.equal(await p.locator('.qrow').count(),5);
 await click('New discovery');
 await p.locator('.qrow').nth(1).click();
 const selected=await p.locator('.qrow.on b').first().innerText();
 assert.equal(await p.locator('.qsplit strong').nth(1).innerText(),selected);
 await click('View chart & studies');
 await p.locator('.quant canvas').first().waitFor();
 await fits();
 await p.locator('.quant .qpanel .spread button').first().click();
 await p.locator('.workspace .quant').waitFor();
 await p.locator('nav button').filter({hasText:'Opportunities'}).click();
 if(q2){
 await click('Combined');
 const names=await p.locator('.qrow span:nth-child(2) b').allInnerTexts();
 assert.equal(names.length,q3?10:8);
 assert.equal(new Set(names).size,q3?10:8);
 if(!q3)assert.ok((await p.locator('.qrow').allInnerTexts()).some(t=>t.includes("Momentum #")&&t.includes("New discovery #")));
 await fits();
}
 await click('Tracking');
 assert.equal(await p.locator('.qtrack').count(),q2?20:10);
 if(q2){assert.match(await p.locator('.qtrack').nth(10).innerText(),/1\/20/);await fits()}
 await click('Sector radar');
 if(q2){await p.locator('.qtabs button').filter({hasText:'Leading ·'}).first().click(); await p.locator('.qtabs button').filter({hasText:'All ·'}).first().click()}
 await p.locator('.qradar button').first().waitFor();
 await fits();
 await p.screenshot({path:path.resolve(root,q3?'q3-sectors-'+width+'.png':q2?'q2-sectors-'+width+'.png':'sectors-'+width+'.png')});
 await p.locator('.qradar button').first().click();
 await p.getByText('Inspect sector',{exact:false}).first().click();
 await p.locator('dialog.sectorPanel').waitFor({state:'hidden'});
 for (const tab of ['Screener','Setups & entries','Recent IPOs','Watchlist']){
   await p.locator('nav button').filter({hasText:tab}).first().click();
   await p.locator('h1').filter({hasText:tab}).first().waitFor();
 }
 for (flag of ['stale','missing']){
  await p.reload();
  await click('Explore opportunities →');
  await p.getByText('No verified opportunity snapshot',{exact:false}).waitFor();
  assert.equal(await p.locator('.qrow').count(),0);
 }
 assert.deepEqual(errors,[]);
 console.log('pass',width);
 await p.close();
}
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
