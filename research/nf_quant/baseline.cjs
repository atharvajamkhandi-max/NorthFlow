// Same local Chromium and disk interception for both builds. No internet requests.
const {chromium}=require("playwright-core"),path=require("node:path"),fs=require('node:fs');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME_BIN});
 try {
 for (const release of ["normal","quant1/web"]){
 const dir=path.resolve(process.env.NORTHFLOW_REPLAY_DIR,'nf_oss',release);
 const ready=[];
 for(let i=0;i<3;i++){
 const p=await b.newPage({viewport:{width:1440,height:940}});
 await p.route("**/*",async route=>{
 const u=new URL(route.request().url());
 if(u.hostname!=="localhost")return route.abort();
 const file=path.resolve(dir,'.'+(u.pathname==='/'?'/index.html':u.pathname));
 if(!file.startsWith(dir+path.sep)||!fs.existsSync(file))return route.fulfill({status:404,body:""});
 return route.fulfill({path:file});
 });
 const start=Date.now();
 await p.goto('http://localhost/');
 await p.locator('.moodstats').waitFor({timeout:15000});
 ready.push(Date.now()-start);
 await p.close();
 }
 console.log(release,ready);
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
