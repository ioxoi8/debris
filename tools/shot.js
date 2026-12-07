// usage: node shot.js url out.png [w h] [evalJs] [waitMs]
const {chromium}=require('/opt/npm-tools/node_modules/playwright');
(async()=>{const [,,url,out,w='1440',h='900',ev='',wait='6000']=process.argv;
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const p=await b.newPage({viewport:{width:+w,height:+h},deviceScaleFactor:1});
const logs=[];p.on('console',m=>logs.push(m.type()+': '+m.text()));p.on('pageerror',e=>logs.push('PAGEERR '+e.message));
await p.goto(url);await p.waitForTimeout(+wait);
if(ev){await p.evaluate(ev);await p.waitForTimeout(2500)}
await p.screenshot({path:out});console.log(logs.slice(0,30).join('\n'));
console.log(await p.evaluate(()=>document.querySelector('#lstat').textContent+' | total='+document.querySelector('#total').textContent));
await b.close()})();
