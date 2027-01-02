// Checks the hunt mode at phone size: the switch, the advice, the sky reports and the WhatsApp links. Nothing is sent to anyone.
// Needs playwright-core and google-chrome, and a pipeline run in site/data. Usage: node hunt_test.js [screenshot folder]
const {chromium}=require('playwright-core'),fs=require('fs'),http=require('http'),path=require('path'),{execFile}=require('child_process');
const SITE=path.join(__dirname,'../site'),OUT=process.argv[2]||'/tmp/shots';fs.mkdirSync(OUT,{recursive:true});
const TY={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css','.png':'image/png','.webmanifest':'application/json'};
const DAY=JSON.parse(fs.readFileSync(SITE+'/data/plan.json')).date,T0=Date.now();
const srv=http.createServer((q,r)=>{const u=q.url.split('?')[0],f=path.join(SITE,u.endsWith('/')?u+'index.html':u);if(!fs.existsSync(f)){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':TY[path.extname(f)]||'text/plain'});
 if(f.endsWith('index.html'))r.end(fs.readFileSync(f,'utf8').replace(/\nrefresh\(\);/,'\nwindow.T_=s=>eval(s);\nrefresh();'));else fs.createReadStream(f).pipe(r)}).listen(8131);
const memo={},ext=q=>memo[q.url().replace(/[?&]t=\d+$/,'')]??=new Promise(res=>{const h=q.headers(),a=['-s','-m','25','--compressed','-A',h['user-agent']||'x','-w','\n%{http_code} %{content_type}','-o','-'];if(h.origin)a.push('-H','Origin: '+h.origin);if(h.referer)a.push('-H','Referer: '+h.referer);a.push(q.url());
 execFile('curl',a,{encoding:'buffer',maxBuffer:3e7},(e,o)=>{const i=o.lastIndexOf(10),[c,t]=o.subarray(i+1).toString().split(' ');res({status:+c||502,body:o.subarray(0,i),headers:{'content-type':t||'','access-control-allow-origin':'*'}})})});
let bad=0;const ok=(n,v,x='')=>{if(!v)bad++;console.log(v?'ok  ':'FAIL',n,x)};
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME||'/usr/bin/google-chrome',args:['--no-sandbox']});
const mk=async o=>{const c=await b.newContext({viewport:{width:o.w||390,height:844},hasTouch:true,deviceScaleFactor:2,serviceWorkers:'block',...(o.geo?{geolocation:{latitude:o.geo[0],longitude:o.geo[1]},permissions:['geolocation']}:{})});const p=await c.newPage();p.met=0;p.on('pageerror',x=>ok('no page error',0,x.message));
 const at=o.at?Date.parse(`${DAY}T${o.at}:00Z`)+(o.next?864e5:0):0;
 await p.route(u=>u.host!=='localhost:8131',async r=>{const u=r.request().url();if(/fonts/.test(u)||o.noext)return r.abort();if(/locationforecast/.test(u))p.met++;const a={...await ext(r.request())};
  // With a pretend clock, the solar wind measurements move along with it.
  if(at&&/rtsw_/.test(u))a.body=JSON.stringify(JSON.parse(a.body).map(x=>({...x,time_tag:new Date(Date.parse(x.time_tag+(/Z$/.test(x.time_tag)?'':'Z'))+at-T0).toISOString().slice(0,19)})));r.fulfill(a)});
 if(at){await p.clock.install({time:at});await p.addInitScript(()=>{const g=navigator.geolocation,o=g.getCurrentPosition.bind(g);g.getCurrentPosition=(f,...x)=>o(v=>f({coords:v.coords,timestamp:Date.now()}),...x)})}await p.goto('http://localhost:8131/');await p.waitForFunction(()=>!document.getElementById('now').disabled,null,{timeout:50000});await p.waitForTimeout(800);return p};
const tx=(p,s)=>p.innerText(s),hunt=async p=>{await p.click('#mode [data-m=hunt]');await p.waitForFunction(()=>!/Checking/.test(document.getElementById('hhead').textContent),null,{timeout:30000});await p.waitForTimeout(600)};
const sum=async(n,p)=>console.log(`\n${n} | ${await tx(p,'#hhead')} | ${await tx(p,'#hsum')} | ${(await tx(p,'#htimes')).replace(/\n+/g,' ')} | ${await tx(p,'#hloc').catch(()=>'')}`);
const jobs={
skibotn:async()=>{const p=await mk({geo:[69.3805,20.2703],at:'20:30'});ok('plan is the start',await p.isVisible('#head')&&await p.isHidden('#hhead'));await hunt(p);await sum('SKIBOTN 21:30',p);
 ok('plan page hidden',await p.isHidden('#head'));ok('clouds for here',await p.locator('#hhere .cl').count()===3);ok('sun card',/Bz reaching/.test(await tx(p,'#hsun')));await p.waitForTimeout(3000);
 await p.screenshot({path:OUT+'/h1.png'});
 await p.click('#hrep [data-r=clear]');const u=new URL(await p.getAttribute('#hlog a','href'));ok('report goes to WhatsApp',u.host==='wa.me',JSON.stringify(u.searchParams.get('text')));ok('exact position in it',/69\.3805,20\.2703/.test(u.searchParams.get('text')));
 console.log('ask:',new URL(await p.getAttribute('#hask','href')).searchParams.get('text'));await p.screenshot({path:OUT+'/h1full.png',fullPage:true});
 ok('no sideways scroll',await p.evaluate(()=>document.documentElement.scrollWidth)<=390);
 const n=p.met;for(let i=0;i<4;i++)await p.evaluate(()=>T_('render()'));ok('no new weather request while standing still',p.met===n,n);
 await p.click('#bar [data-t=map]');ok('switch hidden on Map',await p.isHidden('#mode'));await p.click('#bar [data-t=tonight]');ok('first button goes back to the hunt',await p.isVisible('#hhead'));
 if(await p.locator('#halt .p').count()){await p.locator('#halt .p').first().click();ok('place opens',await p.isVisible('#pname'));await p.click('#back');ok('back to the hunt',await p.isVisible('#hhead'))}
 await p.selectOption('#hpe','28');await sum('home 04',p);
 await p.reload();await p.waitForFunction(()=>!document.getElementById('now').disabled,null,{timeout:50000});await p.waitForTimeout(500);ok('hunt and report are remembered',await p.isVisible('#hhead')&&await p.locator('#hlog .my').count()===1);
 await p.click('#hlog [data-del]');ok('report can be deleted',await p.locator('#hlog .my').count()===0);await p.click('#mode [data-m=plan]');ok('back to the plan',await p.isVisible('#head'));ok('home time is shared with the plan',await p.inputValue('#pe')==='28')},
denied:async()=>{const p=await mk({at:'19:30'});await hunt(p);await sum('NO LOCATION 20:30',p);await p.selectOption('#hfrom','nordkjosbotn');await p.waitForTimeout(3500);await sum('PICKED NKB',p);ok('select follows',await p.inputValue('#from')==='nordkjosbotn');await p.click('#hrep [data-r=gaps]');const t=new URL(await p.getAttribute('#hlog a','href')).searchParams.get('text');ok('no position without GPS',!/google/.test(t),t);await p.screenshot({path:OUT+'/h2.png',fullPage:true})},
late:async()=>{const p=await mk({geo:[69.0458,20.795],at:'23:30'});await hunt(p);await sum('KILPIS 00:30',p);ok('time to go',/drive back/.test(await tx(p,'#hhead')));await p.screenshot({path:OUT+'/h3.png'})},
past:async()=>{const p=await mk({geo:[69.0458,20.795],at:'01:00',next:1});await hunt(p);await sum('02:00',p)},
early:async()=>{const p=await mk({geo:[69.6512,18.9553],w:320});await hunt(p);await sum('TROMSO real time',p);ok('no sideways scroll on a small phone',await p.evaluate(()=>document.documentElement.scrollWidth)<=320);await p.screenshot({path:OUT+'/h4.png',fullPage:true})},
noext:async()=>{const p=await mk({geo:[69.2412,19.5047],at:'20:00',noext:1});await hunt(p);await sum('SOURCES DOWN',p);console.log(await tx(p,'#hdrift'),'|',await tx(p,'#hsun'))}};
await Promise.all(Object.entries(jobs).map(([n,j])=>j().catch(x=>ok(n,0,x.message.slice(0,400)))));
await b.close();srv.close();console.log(bad?`\n${bad} failed`:'\nall passed');process.exit(bad?1:0)})();
