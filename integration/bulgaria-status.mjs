/* DRIVER 2040: integrate into the existing API Bulgaria module, not a new homepage.
   Call mountBulgariaStatus(container, language) from the original module's open handler.
   Diagnostic data only; never use for route guidance, speed limits or safety warnings. */
export function mountBulgariaStatus(container, language='BG') {
  if(!(container instanceof HTMLElement)) throw new TypeError('Existing API module container required');
  const strings={
    BG:['АПИ България','Обновяване…','Получен диагностичен отговор','Няма потвърдени актуални данни','Записи за произшествия','Последна проверка','Само диагностика. Няма потвърдени ограничения или опасности по маршрута. Източникът до моста е по HTTP.'],
    DE:['Bulgarien – Straßenbehörde','Aktualisierung…','Diagnoseantwort empfangen','Keine bestätigten aktuellen Daten','Unfallmeldungen','Letzte Prüfung','Nur Diagnose. Keine bestätigten Tempolimits oder Streckengefahren. Verbindung zur Quelle über HTTP.'],
    EN:['Bulgaria – Road Agency','Updating…','Diagnostic response received','No verified current data','Accident records','Last check','Diagnostics only. No verified speed limits or route hazards. Source connection uses HTTP.']
  };
  const lang=String(language).toUpperCase().split('-')[0];
  const s=strings[lang]||strings.BG;
  const panel=document.createElement('section');
  panel.setAttribute('aria-label',s[0]);
  const status=document.createElement('p');status.setAttribute('role','status');
  const records=document.createElement('p'),checked=document.createElement('p'),note=document.createElement('small');
  note.textContent=s[6];
  panel.append(status,records,checked,note);
  container.append(panel);
  let stopped=false,request=null;
  async function refresh(){
    if(stopped||request)return;
    const controller=new AbortController();request=controller;
    status.textContent=s[1];records.textContent='';checked.textContent='';
    const timeout=setTimeout(()=>controller.abort(),12000);
    try{
      const response=await fetch('https://driver2040-bg-https.onrender.com/api/bulgaria',{signal:controller.signal,cache:'no-store',credentials:'omit'});
      const d=await response.json();
      const t=Date.parse(d.checked_at),age=Date.now()-t;
      if(stopped)return;
      if(!response.ok||d.status!=='json_received'||d.http!==200||!Number.isFinite(t)||age< -60000||age>600000)throw Error('not current');
      status.textContent=s[2];
      records.textContent=s[4]+': '+(Number.isSafeInteger(d.records)&&d.records>=0?d.records:'—');
      checked.textContent=s[5]+': '+new Date(t).toLocaleString(({BG:'bg-BG',DE:'de-DE',EN:'en-GB'})[lang]||'bg-BG');
    }catch{if(!stopped){status.textContent=s[3];records.textContent='';checked.textContent='';}}
    finally{clearTimeout(timeout);request=null;}
  }
  refresh();
  const timer=setInterval(refresh,60000);
  return ()=>{stopped=true;clearInterval(timer);request?.abort();panel.remove();};
}
