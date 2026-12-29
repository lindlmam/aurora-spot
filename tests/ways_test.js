// Opens the page at phone size with the last pipeline run and live sources. Needs playwright-core and google-chrome. Usage: node page_test.js [screenshot folder]
const {chromium}=require('playwright-core'),fs=require('fs'),http=require('http'),path=require('path'),{execFile}=require('child_process');
const SITE=path.join(__dirname,'../site'),OUT=process.argv[2]||'/tmp/shots';fs.mkdirSync(OUT,{recursive:true});
const TY={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css','.css':'text/css','.png':'image/png','.webmanifest':'application/json'};let down=false;
const srv=http.createServer((q,r)=>{const u=q.url.split('?')[0],f=path.join(SITE,u.endsWith('/')?u+'index.html':u);if(down||!fs.existsSync(f)){r.writeHead(down?500:404);if(down)q.socket.destroy();return r.end()}r.writeHead(200,{'content-type':TY[path.extname(f)]||'text/plain'});if(f.endsWith('index.html'))r.end(fs.readFileSync(f,'utf8').replace(/\nrefresh\(\);/,'\nfor(const k of ["lm","doc","busy","ov"])Object.defineProperty(window,k,{get:()=>eval(k)});\nrefresh();'));else fs.createReadStream(f).pipe(r)}).listen(8125);
const seen={},memo={};
// External requests go through curl, so the proxy and certificates of the machine apply.
const ext=(q)=>memo[q.url().replace(/[?&]t=\d+$/,'')]??=new Promise(res=>{const h=q.headers(),a=['-s','-m','25','--compressed','-A',h['user-agent']||'x','-w','\n%{http_code} %{content_type}','-o','-'];if(h.origin)a.push('-H','Origin: '+h.origin);if(h.referer)a.push('-H','Referer: '+h.referer);a.push(q.url());
 execFile('curl',a,{encoding:'buffer',maxBuffer:3e7},(e,o)=>{const i=o.lastIndexOf(10),[c,t]=o.subarray(i+1).toString().split(' ');const host=new URL(q.url()).host;(seen[host]??={})[c]=(seen[host][c]||0)+1;res({status:+c||502,body:o.subarray(0,i),headers:{'content-type':t||'','access-control-allow-origin':'*'}})})});
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
const mk=async(o={})=>{const c=await b.newContext({viewport:{width:390,height:844},hasTouch:true,deviceScaleFactor:1.5,serviceWorkers:o.sw?'allow':'block',...(o.geo?{geolocation:{latitude:o.geo[0],longitude:o.geo[1]},permissions:['geolocation']}:{})});const p=await c.newPage();p.on('pageerror',x=>console.log('PAGEERR',x.message));
 await p.route(u=>u.host!=='localhost:8125',async r=>/fonts|googleapis/.test(r.request().url())||o.noext?r.abort():r.fulfill(await ext(r.request())));
 if(o.at)await p.clock.install({time:new Date(o.at)});await p.goto('http://localhost:8125/');await p.waitForFunction(()=>!document.getElementById('now').disabled,null,{timeout:50000});await p.waitForTimeout(o.geo?4000:300);return p};
const tx=(p,s)=>p.textContent(s),S=(p,n,f)=>p.screenshot({path:`${OUT}/${n}.png`,fullPage:!!f}),tab=async(p,t,w=1500)=>{await p.click(`#bar [data-t=${t}]`);await p.waitForTimeout(w)};

const show=async(p,n,f)=>{console.log('\n'+n,'|',await tx(p,'#hereh'));for(const b of await p.locator('#two button').all())console.log('  ',(await b.innerText()).replace(/\n/g,' / '));await S(p,f)};
const jobs={
a:async()=>{const p=await mk({geo:[69.6512,18.9553]});await show(p,'TROMSO','t1');for(const w of['west','east']){await p.click(`[data-w=${w}]`);await p.waitForTimeout(200);console.log(w,(await p.locator('#opts').innerText()).replace(/\n+/g,' / ').slice(0,1500));await p.locator('#two').scrollIntoViewIfNeeded();await S(p,'t_'+w,1)}await p.selectOption('#ps','16');await p.selectOption('#pe','30');await S(p,'long',1);
 for(const[f,n]of[['sommaroy','t2'],['malangen','t3'],['laksvatn','t4'],['nordkjosbotn','t5'],['holt','t6'],['skibotn','t7'],['kilpisjarvi','t8'],['oteren','t9'],['breivik','t10']]){await p.selectOption('#from',f);await p.waitForTimeout(150);await show(p,f,n)}
 console.log('width',await p.evaluate(()=>document.documentElement.scrollWidth))},
b:async()=>{const p=await mk({geo:[69.2412,19.5047]});await show(p,'GPS NKB','n1');await p.locator('.chips button').first().click();await p.waitForTimeout(1500);console.log('OPENED',await tx(p,'#pname'),await tx(p,'#pcn'));await tab(p,'map',2000);await S(p,'n2')}};
await Promise.all(Object.entries(jobs).map(([n,j])=>j().catch(x=>console.log('FAIL',n,x.message.slice(0,400)))));
console.log(JSON.stringify(seen));await b.close();srv.close();process.exit()})();