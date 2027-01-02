// Three pretend phones in one group: invite, sharing, reports, questions, map, removing and leaving.
// DB="psql arguments" uses a local Postgres with database/groups.sql loaded (without the pg_cron lines). Without DB it uses the live database, and deletes what it made.
// Needs playwright-core and google-chrome, and a pipeline run in site/data. Usage: DB="-h /tmp/pg -p 5499 -U postgres -d h" node group_test.js [screenshot folder]
const {chromium}=require('playwright-core'),fs=require('fs'),http=require('http'),path=require('path'),{execFile}=require('child_process');
const SITE=path.join(__dirname,'../site'),OUT=process.argv[2]||'/tmp/shots';fs.mkdirSync(OUT,{recursive:true});
const TY={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css','.png':'image/png','.webmanifest':'application/json'},DAY=JSON.parse(fs.readFileSync(SITE+'/data/plan.json')).date;
const srv=http.createServer((q,r)=>{const u=q.url.split('?')[0],f=path.join(SITE,u.endsWith('/')?u+'index.html':u);if(!fs.existsSync(f)){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':TY[path.extname(f)]||'text/plain'});
 if(f.endsWith('index.html'))r.end(fs.readFileSync(f,'utf8').replace(/\nrefresh\(\);/,'\nwindow.T_=s=>eval(s);\nrefresh();'));else fs.createReadStream(f).pipe(r)}).listen(8132);
const run=(c,a)=>new Promise(res=>execFile(c,a,{encoding:'buffer',maxBuffer:3e7},(e,o,s)=>res([o,String(s)])));
const cors={'access-control-allow-origin':'*','access-control-allow-headers':'*'};let down=0,calls=0;
async function api(q){if(q.method()==='OPTIONS')return{status:204,headers:cors};calls++;const fn=q.url().split('/').pop(),b=q.postDataJSON();
 if(process.env.DB){const args=Object.entries(b).map(([k,v])=>k+'=>'+(v==null?'null':typeof v==='number'?v:`'${String(v).replace(/'/g,"''")}'`)).join(','),[o,s]=await run('psql',[...process.env.DB.split(' '),'-Atq','-c','set role anon','-c',`select public.${fn}(${args})`]),m=/ERROR:\s+(.*)/.exec(s);return{status:m?400:200,headers:{...cors,'content-type':'application/json'},body:m?JSON.stringify({message:m[1]}):String(o).trim()}}
 const h=q.headers(),[o]=await run('curl',['-s','-m','20','-w','\n%{http_code}','-H','apikey: '+h.apikey,'-H','Content-Type: application/json','--data-raw',q.postData(),q.url()]),i=o.lastIndexOf(10);return{status:+o.subarray(i+1)||502,headers:{...cors,'content-type':'application/json'},body:o.subarray(0,i)}}
let bad=0;const ok=(n,v,x='')=>{if(!v)bad++;console.log(v?'ok  ':'FAIL',n,x)};
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME||'/usr/bin/google-chrome',args:['--no-sandbox']});
const mk=async(geo,hash='')=>{const c=await b.newContext({viewport:{width:390,height:844},hasTouch:true,deviceScaleFactor:2,serviceWorkers:'block',geolocation:{latitude:geo[0],longitude:geo[1]},permissions:['geolocation','clipboard-read','clipboard-write']});const p=await c.newPage();p.ctx=c;p.on('pageerror',x=>ok('no page error',0,x.message));
 await p.route(u=>u.host!=='localhost:8132',async r=>/supabase/.test(r.request().url())?down?r.abort():r.fulfill(await api(r.request())):r.abort());
 await p.goto('http://localhost:8132/'+hash);await p.waitForFunction(()=>!document.getElementById('now').disabled,null,{timeout:30000});await p.waitForTimeout(400);return p};
const tx=(p,s)=>p.innerText(s),until=(p,s,re)=>p.waitForFunction(([s,re])=>new RegExp(re).test(document.querySelector(s)?.textContent||''),[s,re],{timeout:15000}).then(()=>1,()=>0),sync=p=>p.evaluate(()=>T_('gsAt=0;gsync()'));
try{
const a=await mk([69.3805,20.2703]);await a.click('#mode [data-m=hunt]');await a.fill('#gname','Ann <b>');await a.fill('#ggroup','Test crew');await a.screenshot({path:OUT+'/g0.png'});await a.click('#gmake');ok('group made',await until(a,'#gh','Test crew'),await tx(a,'#gerr').catch(()=>''));ok('names are shown as plain text',/Ann <b>/.test(await tx(a,'#glist')));
await a.evaluate(()=>{navigator.share=undefined});await a.click('#ginvite');await a.waitForTimeout(300);const link=await a.evaluate(()=>navigator.clipboard.readText());ok('invite link',/#join=[0-9a-f]{32}$/.test(link));
const h=link.slice(link.indexOf('#'));const[p2,p3]=await Promise.all([mk([69.2412,19.5047],h),mk([69.6345,18.0208],h)]);ok('invited phone opens the join form',await p2.isVisible('#gjoin')&&await p2.isHidden('#gmake'));ok('link is taken out of the address',!p2.url().includes('join'));
await p2.fill('#gname','Bo');await p2.click('#gjoin');await until(p2,'#gh','Test crew');await p3.fill('#gname','Cleo');await p3.click('#gjoin');ok('three members',await until(p3,'#glist','Cleo')&&await p3.locator('#glist .my').count()===3);
ok('nobody shares by itself',(await tx(p3,'#glist')).match(/Not sharing/g)?.length===3);
await p2.click('#gshare');await until(p2,'#glist','Now near|Now at');await p3.click('#hrep [data-r=clear]');ok('report reaches the group',await until(p3,'#hmsg','Your group sees'),await tx(p3,'#hmsg'));
await p2.click('#hask2');await until(p2,'#hmsg','Asked');await sync(a);ok('position and report seen by others',await until(a,'#glist','Now .*Nordkjosbotn')&&await until(a,'#glist','Clear sky'),(await tx(a,'#glist')).replace(/\n+/g,' / '));
ok('question shown',/Bo asks/.test(await tx(a,'#gasks')));await a.click('#hrep [data-r=gaps]');await until(a,'#hmsg','Your group sees');ok('question goes away after an answer',await a.isHidden('#gasks'));
await a.locator('#gsec').scrollIntoViewIfNeeded();await a.evaluate(()=>document.getElementById('gsec').scrollIntoView());await a.screenshot({path:OUT+'/g1.png'});
await a.click('#bar [data-t=map]');await a.waitForTimeout(1500);ok('both co-workers on the map',await a.locator('#lmap .pl.gr').count()===2,(await a.locator('#lmap .pl.gr').allInnerTexts()).join(' | '));await a.screenshot({path:OUT+'/g2.png'});await a.click('#bar [data-t=tonight]');
await p2.ctx.setGeolocation({latitude:69.3759,longitude:19.3739});await p2.waitForTimeout(500);await sync(p2);await sync(a);ok('position follows',await until(a,'#glist','Laksvatn'));
await p2.click('#gshare');await until(p2,'#gshare','^Share');await sync(a);ok('stop deletes the position',await until(a,'#glist','Bo.*Not sharing'));
await p3.click('#hlog [data-del]');await p3.waitForTimeout(600);await sync(a);ok('deleted report is gone for others',await a.waitForFunction(()=>!/Clear sky/.test(document.getElementById('glist').textContent),null,{timeout:8000}).then(()=>1,()=>0));
ok('only the maker can remove',await p3.isHidden('#gedit'));await a.click('#gedit');await a.locator('#glist .my',{hasText:'Cleo'}).locator('[data-rm]').click();await a.locator('#glist .my',{hasText:'Cleo'}).locator('[data-rm]').click();await until(a,'#gmsg','Removed');await sync(p3);ok('removed phone is told',await until(p3,'#gerr','no longer in this group'));
await p3.evaluate(h=>{location.hash=h},h);await p3.waitForTimeout(300);await p3.click('#gjoin');ok('old invite is dead',await until(p3,'#gerr','no longer works'));
down=1;await p2.click('#hrep [data-r=cloud]');ok('no connection is said plainly',await until(p2,'#hmsg','Not sent to your group'),await tx(p2,'#hmsg'));down=0;
await p2.reload();await p2.waitForFunction(()=>!document.getElementById('now').disabled);ok('group is remembered',await until(p2,'#glist','Ann'));
ok('no sideways scroll',await a.evaluate(()=>document.documentElement.scrollWidth)<=390);
}catch(x){ok('run',0,x.message.slice(0,400))}
finally{down=0;for(const c of b.contexts())for(const p of c.pages())await p.evaluate(()=>T_("team&&rpc('leave',{secret:team.s}).then(()=>{team=null;keepG()})")).catch(()=>{});
if(process.env.DB)ok('nothing left in the database',String((await run('psql',[...process.env.DB.split(' '),'-Atc','select (select count(*) from hunt.groups)+(select count(*) from hunt.members)+(select count(*) from hunt.reports)']))[0]).trim()==='0');
console.log('calls',calls);await b.close();srv.close();console.log(bad?`${bad} failed`:'all passed');process.exit(bad?1:0)}})();
