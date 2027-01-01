// The shared forecast: how many requests a phone makes when the copy from GitHub is fresh, old or missing. Nothing real is asked.
const {chromium}=require('playwright-core'),fs=require('fs'),path=require('path');const SITE=path.join(__dirname,'../site');
const TY={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css'};
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']}),base=JSON.parse(fs.readFileSync(path.join(SITE,'data/plan.json')));
const run=async(name,o,f)=>{const n={met:[],osrm:0};let bad=0;const c=await b.newContext({viewport:{width:390,height:844},serviceWorkers:'block',...(o.at?{geolocation:{latitude:o.at[0],longitude:o.at[1]},permissions:['geolocation']}:{})}),p=await c.newPage();p.on('pageerror',x=>{bad++;console.log('PAGEERR',x.message)});
 await p.route('**/*',r=>{const u=new URL(r.request().url()),H={'access-control-allow-origin':'*'};
  if(u.pathname.includes('locationforecast')){n.met.push(Date.now());if(o.down)return r.abort();return r.fulfill({json:{properties:{timeseries:base.hours.map((_,i)=>({time:new Date(Date.parse(base.t0)+i*36e5).toISOString(),data:{instant:{details:{cloud_area_fraction_low:1,cloud_area_fraction_medium:2,cloud_area_fraction_high:3,wind_speed:4,air_temperature:-5}}}}))}},headers:H})}
  if(u.host==='router.project-osrm.org'){n.osrm++;const k=u.pathname.split(';').length;return r.fulfill({json:{code:'Ok',durations:[Array.from({length:k},(_,i)=>i*60)]},headers:H})}
  if(u.host!=='localhost:8127')return r.abort();
  if(u.pathname.endsWith('plan.json')){const t=new Date(Date.now()-o.age*6e4).toISOString();return r.fulfill({json:{...base,updatedAt:t,weatherAt:o.none?null:t}})}
  const f=path.join(SITE,u.pathname==='/'?'index.html':u.pathname);return fs.existsSync(f)?r.fulfill({body:fs.readFileSync(f),contentType:TY[path.extname(f)]||'text/plain'}):r.fulfill({status:404})});
 if(!o.late)await p.addInitScript(d=>localStorage.setItem('trip',JSON.stringify({d,s:19,e:28})),base.date);
 if(o.mine)await p.addInitScript(()=>localStorage.setItem('mine',JSON.stringify([{id:'my1',name:'Parking',lat:69.7,lon:18.7}])));
 const ready=()=>p.waitForFunction(()=>!document.getElementById('now').disabled,null,{timeout:40000});await p.goto('http://localhost:8127/');await ready();await p.waitForTimeout(600);
 const t=async s=>(await p.textContent(s)).trim(),say=async w=>console.log(name,w||'','| MET',n.met.length,'| drive times',n.osrm,'|',await t('#when'),'|',await t('#state'));await say();
 if(f)await f({p,c,n,t,ready,say});await c.close()};
await run('FRESH',{age:5,at:[69.65,18.95]},async x=>{await x.p.evaluate(()=>document.querySelector('#list [data-id=sommaroy]').click());await x.p.waitForTimeout(800);await x.say('place open');console.log('  ',(await x.t('#skysub')).slice(0,60));await x.p.click('#now');await x.ready();await x.say('after refresh')});
await run('OLD',{age:150,at:[69.40,19.9]},async x=>{const id='Sommarøy';await x.p.evaluate(()=>document.querySelector('#list [data-id=sommaroy]').click());await x.p.waitForTimeout(4200);await x.say('opened '+id);console.log('  ',(await x.t('#skysub')).slice(0,60));await x.c.setGeolocation({latitude:69.41,longitude:19.92});await x.p.click('#now');await x.ready();await x.p.waitForTimeout(500);await x.say('refresh 1 km on')});
await run('OLD, MET DOWN',{age:150,down:1});await run('NO MET IN RUN',{age:5,none:1});await run('VERY OLD',{age:400});await run('OLD, TOO LATE',{age:150,late:1});await run('OWN PLACE',{age:5,mine:1});
await b.close()})();
