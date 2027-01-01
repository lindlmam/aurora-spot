// Refresh with a GitHub key: GitHub is played by this test, nothing real is started. Usage: node key_test.js [screenshot folder]
const {chromium}=require('playwright-core'),fs=require('fs'),http=require('http'),path=require('path');
const SITE=path.join(__dirname,'../site'),OUT=process.argv[2]||'/tmp/shots';fs.mkdirSync(OUT,{recursive:true});
const TY={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css'};
const KEY='github_pat_'+'A1b2'.repeat(12);
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
const run=async(name,o,f)=>{const st={at:Date.now()-o.age*6e4,runs:[{id:1,status:o.running?'in_progress':'completed',conclusion:o.running?null:'success'}],sent:0,calls:0,leak:0};
 const c=await b.newContext({viewport:{width:390,height:844},hasTouch:true,deviceScaleFactor:1.5,serviceWorkers:'block'}),p=await c.newPage();p.on('pageerror',x=>console.log('PAGEERR',x.message));
 const base=JSON.parse(fs.readFileSync(path.join(SITE,'data/plan.json')));
 await p.route('**/*',async r=>{const q=r.request(),u=new URL(q.url()),auth=q.headers().authorization;if(u.host!=='api.github.com'&&(auth||q.url().includes(KEY)))st.leak++;
  if(u.host==='api.github.com'){st.calls++;if(q.method()==='OPTIONS')return r.fulfill({status:204,headers:{'access-control-allow-origin':'*','access-control-allow-headers':'Authorization, Content-Type','access-control-allow-methods':'GET, POST'}});
   const H={'access-control-allow-origin':'*'};if(o.bad)return r.fulfill({status:o.bad,headers:H,body:'{}'});
   if(q.method()==='POST'){st.sent++;if(o.noWrite)return r.fulfill({status:403,headers:H,body:'{}'});st.runs=[{id:2,status:'in_progress',conclusion:null}];setTimeout(()=>{st.runs=[{id:2,status:'completed',conclusion:o.fail?'failure':'success'}];if(!o.fail)st.at=Date.now()},9000);return r.fulfill({status:204,headers:H})}
   return r.fulfill({json:{workflow_runs:st.runs},headers:H})}
  if(u.host==='api.met.no'&&u.pathname.includes('locationforecast'))return r.fulfill({json:{properties:{timeseries:[]}},headers:{'access-control-allow-origin':'*'}});
  if(u.host!=='localhost:8124')return r.abort();
  if(u.pathname.endsWith('plan.json'))return r.fulfill({json:{...base,updatedAt:new Date(st.at).toISOString()}});
  const file=path.join(SITE,u.pathname==='/'?'index.html':u.pathname);return fs.existsSync(file)?r.fulfill({body:fs.readFileSync(file),contentType:TY[path.extname(file)]||'text/plain'}):r.fulfill({status:404})});
 if(o.running)setTimeout(()=>{st.runs=[{id:1,status:'completed',conclusion:'success'}];st.at=Date.now()},14000);
 if(o.key)await p.addInitScript(k=>localStorage.setItem('ghkey',JSON.stringify(k)),KEY);
 const ready=()=>p.waitForFunction(()=>!document.getElementById('now').disabled,null,{timeout:50000});
 await p.goto('http://localhost:8124/');await ready();
 const t=async s=>(await p.textContent(s)).trim();await f({p,st,t,ready,shot:n=>p.screenshot({path:`${OUT}/${n}.png`})}).catch(x=>console.log('FAIL',name,x.message.slice(0,300)));
 console.log(name,'| started',st.sent,'| calls',st.calls,'| key leaked',st.leak);await c.close()};
const tap=async({p,ready})=>{await p.click('#now');await p.waitForTimeout(300);await ready()};
const done=(p)=>p.waitForFunction(()=>!/updating/.test(document.getElementById('when').textContent)&&!document.getElementById('now').disabled&&!/is loading a new/.test(document.getElementById('jobt').textContent),null,{timeout:60000});
const open=p=>p.evaluate(()=>{const d=document.getElementById('ghD');d.open=true;d.scrollIntoView()});
await Promise.all([
run('NO KEY',{age:40},async x=>{await tap(x);console.log(' no key:',await x.t('#jobt')||'(quiet)')}),
run('TAP OLD',{age:40,key:1},async x=>{await x.p.waitForTimeout(500);console.log(' before tap started',x.st.sent);await tap(x);await x.p.waitForTimeout(500);console.log(' ',await x.t('#when'),'|',await x.t('#jobt'));await x.shot('k_run');await tap(x);await done(x.p);console.log('  after:',await x.t('#when'),'|',await x.t('#jobt')||'(quiet)')}),
run('TAP FRESH',{age:5,key:1},async x=>{await tap(x);console.log(' ',await x.t('#jobt'))}),
run('OPEN OLD',{age:90,key:1},async x=>{await done(x.p);console.log(' ',await x.t('#when'))}),
run('ALREADY RUNNING',{age:40,key:1,running:1},async x=>{await tap(x);await done(x.p);console.log(' ',await x.t('#when'))}),
run('RUN FAILS',{age:40,key:1,fail:1},async x=>{await tap(x);await done(x.p);console.log(' ',await x.t('#jobt'))}),
run('KEY EXPIRED',{age:40,key:1,bad:401},async x=>{await tap(x);await x.p.waitForTimeout(500);console.log(' ',await x.t('#jobt'))}),
run('SETUP',{age:5},async x=>{const{p,t}=x;await open(p);await x.shot('k_set');await p.fill('#ghk','ghp_abcdefghijklmnopqrstuvwxyz');await p.click('#ghs');console.log(' ',await t('#ghm'));await p.fill('#ghk',KEY);await p.click('#ghs');await p.waitForTimeout(800);console.log(' ',await t('#ghm'),'| saved',await p.evaluate(k=>localStorage.ghkey===JSON.stringify(k),KEY),'| form hidden',await p.isHidden('#ghS'));await x.shot('k_on');await done(p);console.log('  after:',await t('#when'));
 console.log('  width',await p.evaluate(()=>document.documentElement.scrollWidth));await p.click('#ghx');console.log(' ',await t('#ghm'),'| gone',await p.evaluate(()=>localStorage.ghkey===undefined))}),
run('SETUP NO WRITE',{age:5,noWrite:1},async x=>{const{p,t}=x;await open(p);await p.fill('#ghk',KEY);await p.click('#ghs');await p.waitForTimeout(800);console.log(' ',await t('#ghm'),'| saved',await p.evaluate(()=>!!localStorage.ghkey))})]);
await b.close();process.exit()})();
