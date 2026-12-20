const http=require('node:http');
const origin='http://116.203.27.226/driver2040-bg/status.json';
const base={source:'АПИ България / DATEX II / Accident',diagnostic_only:true,origin_transport:'http_unverified',speed_limits:null,hazards_5km:null};
let pending=null,last=null;
async function read(){
 if(last&&Date.now()-last.at<15000)return last.value;
 if(pending)return pending;
 pending=(async()=>{let value;
 try{
 const r=await fetch(origin,{redirect:'error',signal:AbortSignal.timeout(6000),cache:'no-store'});
 if(!r.ok)throw Error('origin HTTP '+r.status);
 const reader=r.body.getReader(),chunks=[];let size=0;
 for(;;){const {done,value}=await reader.read();if(done)break;size+=value.length;if(size>131072){await reader.cancel();throw Error('oversize');}chunks.push(Buffer.from(value));}
 const d=JSON.parse(Buffer.concat(chunks).toString('utf8'));
 const t=Date.parse(d.checked_at),age=Date.now()-t;
 const valid=d.status==='json_received'&&d.http===200&&Number.isFinite(t)&&age>=-60000&&age<=600000;
 value={...base,status:valid?'json_received':'unavailable_or_stale',http:typeof d.http==='number'?d.http:null,checked_at:Number.isFinite(t)?new Date(t).toISOString():null,records:valid&&Number.isSafeInteger(d.records)&&d.records>=0?d.records:null};
 }catch{value={...base,status:'unavailable',records:null};}
 last={at:Date.now(),value};return value;
 })();
 try{return await pending;}finally{pending=null;}
}
const page='<!doctype html><html lang="bg"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>АПИ България — DRIVER 2040</title><style>body{font:18px system-ui;background:#102033;color:#fff;padding:22px;max-width:640px;margin:auto}section{border:1px solid #536474;padding:16px;border-radius:12px}small{color:#c7d4e2}button{padding:10px;font:inherit}</style><h1>АПИ България</h1><section><p id="s">Проверка…</p><p id="h"></p><p id="n"></p><p id="t"></p><button id="b">Обнови</button></section><p><small>Само диагностика. Връзката до Hetzner все още е по HTTP. Данните не са потвърждение за безопасен маршрут.</small></p><script>async function refresh(){try{const r=await fetch("/api/bulgaria",{cache:"no-store"});const d=await r.json();document.querySelector("#s").textContent=d.status==="json_received"?"Получен диагностичен отговор":"Няма актуални данни";document.querySelector("#h").textContent="HTTP от АПИ: "+(d.http??"—");document.querySelector("#n").textContent="Записи за произшествия: "+(d.records??"—");document.querySelector("#t").textContent="Последна проверка: "+(d.checked_at?new Date(d.checked_at).toLocaleString("bg-BG"):"—");}catch{document.querySelector("#s").textContent="Няма връзка";}}document.querySelector("#b").onclick=refresh;refresh();setInterval(refresh,60000);</script></html>';
http.createServer(async(req,res)=>{
res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');
const path=req.url.split('?')[0];if(path==='/healthz'){res.setHeader('Content-Type','application/json');return res.end('{"ok":true}');}
if(path==='/api/bulgaria'){res.setHeader('Access-Control-Allow-Origin','*');res.setHeader('Access-Control-Allow-Methods','GET, OPTIONS');if(req.method==='OPTIONS'){res.writeHead(204);return res.end();}if(req.method!=='GET'){res.writeHead(405);return res.end();}const d=await read();res.writeHead(d.status==='json_received'?200:503,{'Content-Type':'application/json; charset=utf-8'});return res.end(JSON.stringify(d));}
if(path==='/'&&req.method==='GET'){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});return res.end(page);}
res.writeHead(404);res.end();
}).listen(Number(process.env.PORT)||10000,'0.0.0.0');
