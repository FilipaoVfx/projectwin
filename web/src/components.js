import {escapeHtml as e,money,labelCurrency,dayLabel} from './domain.js';
const paths={
 home:'<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
 wallet:'<path d="M20 8V5a2 2 0 0 0-2-2H5a3 3 0 0 0 0 6h16v12H5a3 3 0 0 1-3-3V6"/><path d="M21 12h-6v6h6"/><path d="M18 15h.01"/>',
 arrowDown:'<path d="m6 6 12 12M7 18h11V7"/>',arrowUp:'<path d="M6 18 18 6M7 6h11v11"/>',
 exchange:'<path d="M4 8a8 8 0 0 1 13-4l3 3M20 2v5h-5M20 16a8 8 0 0 1-13 4l-3-3M4 22v-5h5"/>',
 spark:'<path d="m12 2 2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5z"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',chevron:'<path d="m9 5 7 7-7 7"/>',down:'<path d="m6 9 6 6 6-6"/>',back:'<path d="m14 5-7 7 7 7"/>',
 bell:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 10h18c0-3-3-3-3-10M10 22h4"/>',
 help:'<circle cx="12" cy="12" r="9"/><path d="M9.2 9a3 3 0 0 1 5.6 1c0 2-2.8 2-2.8 4M12 17h.01"/>',
 eye:'<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
 eyeOff:'<path d="m3 3 18 18M10.5 5A13 13 0 0 1 22 12a18 18 0 0 1-3 4M6.5 6.5A18 18 0 0 0 2 12s3 7 10 7a12 12 0 0 0 5-1M10 10a3 3 0 0 0 4 4"/>',
 pig:'<path d="M5 9a8 8 0 0 1 12-3l3-2v5l2 2v5l-3 1-1 4h-3l-1-3H9l-1 3H5l-1-5-2-1v-4h3ZM8 6V3h7M15 10h.01"/>',
 users:'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M22 21v-2a4 4 0 0 0-3-3.8M16 3a4 4 0 0 1 0 8"/><circle cx="9" cy="7" r="4"/>',
 user:'<circle cx="12" cy="7" r="4"/><path d="M4 21v-2a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v2"/>',
 shield:'<path d="m12 2 8 3v7c0 5-8 10-8 10S4 17 4 12V5z"/><path d="m8 12 3 3 5-6"/>',
 lock:'<rect x="4" y="10" width="16" height="12" rx="3"/><path d="M8 10V6a4 4 0 0 1 8 0v4M12 15v3"/>',
 check:'<path d="m5 12 4 4L19 6"/>',checkCircle:'<circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/>',
 warning:'<path d="m12 3 10 18H2zM12 9v5M12 17h.01"/>',
 clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
 plane:'<path d="m2 9 20-7-7 20-4-9-9-4ZM11 13 22 2"/>',
 globe:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a18 18 0 0 1 0 18 18 18 0 0 1 0-18"/>',
 card:'<rect x="2" y="4" width="20" height="16" rx="3"/><path d="M2 9h20M6 15h3"/>',
 chart:'<path d="M3 3v18h18M7 16l4-6 4 3 6-9"/>',trend:'<path d="m3 17 6-6 4 4 8-10M15 5h6v6"/>',
 calendar:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 2v6M17 2v6M3 11h18M8 15h.01M12 15h.01M16 15h.01"/>',
 file:'<path d="M14 2H5v20h14V7zM14 2v5h5M8 12h8M8 16h6"/>',
 camera:'<path d="M8 4h8l2 3h4v14H2V7h4z"/><circle cx="12" cy="13" r="4"/>',
 receipt:'<path d="m4 2 2 2 2-2 2 2 2-2 2 2 2-2 2 2 2-2v20l-2-2-2 2-2-2-2 2-2-2-2 2-2-2-2 2zM8 8h8M8 12h8M8 16h4"/>',
 settings:'<path d="M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM9 3l-1 3-3 1-2 4 2 3v4l4 3 3-1 3 1 4-3v-4l2-3-2-4-3-1-1-3z"/>',
 dots:'<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
 send:'<path d="m22 2-7 20-4-9-9-4zM11 13 11 11 22 2"/>',
 close:'<path d="m6 6 12 12M6 18 18 6"/>',
 pause:'<path d="M8 5v14M16 5v14"/>',play:'<path d="m6 3 15 9-15 9z"/>',
 download:'<path d="M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5"/>',upload:'<path d="M12 16V3m-5 5 5-5 5 5M3 16v5h18v-5"/>',
 target:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
 laptop:'<rect x="4" y="3" width="16" height="12" rx="2"/><path d="m4 15-2 6h20l-2-6"/>',
 refresh:'<path d="M20 7a9 9 0 1 0 1 9M20 2v6h-6"/>',link:'<path d="m10 13 4-4M8 16l-2 2a4 4 0 0 1-6-6l5-5a4 4 0 0 1 6 0M16 8l2-2a4 4 0 0 1 6 6l-5 5a4 4 0 0 1-6 0"/>',
 code:'<path d="m8 5-6 7 6 7M16 5l6 7-6 7M14 3l-4 18"/>',
 sliders:'<path d="M3 6h6M15 6h6M3 18h6M15 18h6"/><circle cx="12" cy="6" r="3"/><circle cx="12" cy="18" r="3"/>',
 qr:'<path d="M3 3h6v6H3zM15 3h6v6h-6zM3 15h6v6H3zM15 15h3v3h3v3h-6zM21 12v3M12 3v3M12 12v3"/>',
 gift:'<path d="M3 8h18v5H3zM5 13v8h14v-8M12 8v13M12 8C2 8 5 0 9 3l3 5c10 0 7-8 3-5z"/>',
 arrowRight:'<path d="M3 12h18m-6-6 6 6-6 6"/>',coffee:'<path d="M3 7h13v11a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3zM16 7h3a3 3 0 0 1 0 6h-3M6 2v2M10 2v2"/>',
 copy:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V3H3v13h5"/>',inbox:'<path d="m5 3-3 11v7h20v-7L19 3zM2 14h6l2 3h4l2-3h6"/>',logout:'<path d="M9 3H3v18h6M8 12h14m-5-5 5 5-5 5"/>'
};
export function icon(name,size=22,cls=''){return `<svg class="icon ${e(cls)}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name]||paths.spark}</svg>`;}
export function button(action,label,{ic,cls='btn',id,extra='',disabled=false}={}){return `<button type="button" class="${e(cls)}" data-action="${e(action)}"${id?` data-id="${e(id)}"`:''} ${disabled?'disabled':''} ${extra}>${ic?icon(ic,18):''}<span>${e(label)}</span></button>`;}
export function avatar(name,id='',size=''){const index=[...String(id||name)].reduce((s,c)=>s+c.charCodeAt(0),0)%4;return `<span class="avatar av-${index} ${e(size)}" aria-label="${e(name)}">${e(String(name||'?').slice(0,1).toUpperCase())}</span>`;}
export function assetIcon(cur,size=''){return `<span class="asset-icon ${e(size)} ${cur==='COLt'?'flag-col':cur==='BRAt'?'flag-br':cur==='USDT'?'coin-usdt':cur==='USDC'?'coin-usdc':'coin-other'}">${cur==='COLt'?'':cur==='BRAt'?'<i></i>':cur==='USDT'?'\u20ae':cur==='USDC'?'$':e(cur.slice(0,1))}</span>`;}
export function cash(value,cur='COLt',hidden=false){return hidden?'\u2022\u2022\u2022\u2022\u2022\u2022':money(value,cur);}
export function badge(text,tone='neutral'){return `<span class="badge ${e(tone)}">${e(text)}</span>`;}
export function heading(eyebrow,title,subtitle='',actions=''){return `<div class="page-heading"><div>${eyebrow?`<p class="eyebrow">${e(eyebrow)}</p>`:''}<h1>${e(title)}</h1>${subtitle?`<p class="page-subtitle">${e(subtitle)}</p>`:''}</div>${actions?`<div class="heading-actions">${actions}</div>`:''}</div>`;}
export function panelTitle(title,action='',iconName){return `<div class="panel-title"><h2>${iconName?icon(iconName,20):''}${e(title)}</h2>${action}</div>`;}
export function progress(value,total,cls=''){const pct=Math.max(0,Math.min(100,(Number(value)/Number(total)||0)*100));return `<div class="progress ${e(cls)}" role="progressbar" aria-label="Avance de la meta" aria-valuenow="${Math.round(pct)}" aria-valuemin="0" aria-valuemax="100"><span style="width:${pct}%"></span></div>`;}
export function note(text,tone='neutral',ic='shield'){return `<div class="notice ${e(tone)}">${icon(ic,19)}<span>${e(text)}</span></div>`;}
export function unavailable(s,key){const err=s.errors[key];return `<div class="empty-state">${icon(err?'link':'inbox',32)}<h3>${err?'M\u00f3dulo pendiente de conexi\u00f3n':'Todav\u00eda no hay datos'}</h3><p>${e(err?.message||'Lo que registres aparecer\u00e1 aqu\u00ed.')}</p>${err?'<a class="text-link" href="#configuracion">Revisar conexi\u00f3n '+icon('arrowRight',16)+'</a>':''}</div>`;}
export function list(s,key){return Array.isArray(s.data[key])?s.data[key]:[];}
export const STATE_LABELS={propuesta:'Propuesta',esperando_tu_ok:'Pide tu permiso',esperando_belo:'Falta confirmar',completada:'Confirmada',bloqueada:'Bloqueada por tus reglas',rechazada:'Rechazada por ti',rechazada_en_belo:'Rechazada en Belo',vencida:'Vencida',fallida:'Fallida',en_proceso:'En proceso'};
export function operationCard(o){const amount=o.cotizacion?.sale?.[0]||{},kind=o.tipo==='aporte'?'Aporte grupal':o.tipo==='ahorro'?'Ahorro personal':o.tipo==='conversion'?'Intercambio':'Transferencia';const risk=o.riesgo?.nivel==='alto';const status=o.estado==='bloqueada'?'danger':o.estado==='completada'?'success':risk?'warning':'mint';return `<article class="decision-card ${risk?'risk-card':''}"><div class="decision-top"><span class="tile-icon ${risk?'amber':'mint'}">${icon(risk?'shield':o.tipo==='aporte'?'users':'exchange',23)}</span><div class="grow"><h3>${e(kind)}</h3><p>${e(o.cotizacion?.entra?.destino||o.solicitud?.destino||o.cotizacion?.entra?.moneda||'Tu cuenta')}</p></div>${badge(STATE_LABELS[o.estado]||o.estado,status)}</div><div class="decision-amount">${money(amount.monto,amount.moneda)} <small>${e(labelCurrency(amount.moneda||''))}</small></div><p class="decision-reason">${e(o.explicacion)}</p>${risk?note('Destino no habitual. Requiere una revisi\u00f3n adicional antes de autorizar.','warning','warning'):''}<div class="decision-bottom"><span>${icon('lock',14)}No ejecuta sin tu permiso</span>${button('operation',o.estado==='esperando_tu_ok'?(risk?'Revisar alerta':'Revisar propuesta'):o.estado==='esperando_belo'?'Ver confirmaci\u00f3n':'Ver detalle',{id:o.id,ic:'arrowRight',cls:!risk?'btn btn-small btn-primary':'btn btn-small btn-warning'})}</div></article>`;}
export function movementRows(movements,hidden=false,limit=50){return movements.slice(0,limit).map(m=>{const incoming=m.tipo==='deposit',reservation=m.tipo==='reserva';return `<button class="movement-row" type="button" data-action="movement" data-id="${e(m.id)}"><span class="tile-icon ${incoming?'mint':reservation?'purple':'muted'}">${icon(incoming?'arrowDown':reservation?'pig':m.tipo==='swap'?'exchange':'arrowUp',21)}</span><span class="grow"><strong>${e(m.contraparte||m.tipo)}</strong><small>${e(reservation?'Asignaci\u00f3n virtual':incoming?'Ingreso recibido':m.tipo==='swap'?'Intercambio':'Movimiento')} \u00b7 ${e(dayLabel(m.creado))}</small></span><span class="movement-value ${incoming?'positive':''}">${incoming&&!hidden?'+ ':''}${cash(m.monto,m.moneda,hidden)}<small>${e(labelCurrency(m.moneda))}</small></span>${icon('chevron',16)}</button>`;}).join('');}
export function groupCard(g,s,compact=false){const members=g.miembros||[],percent=Math.round(Number(g.ahorrado)/Number(g.meta)*100)||0;return `<a href="#grupo/${encodeURIComponent(g.id)}" class="group-card ${compact?'compact':''}"><div class="group-card-top"><span class="tile-icon ${g.icono==='plane'?'purple':'mint'}">${icon(g.icono||'users',24)}</span>${icon('arrowUp',20)}</div><h3>${e(g.nombre)}</h3><p>${e(g.descripcion||'Una meta para compartir.')}</p><div class="group-amount">${cash(g.ahorrado,g.moneda,s.hidden)}<small>de ${cash(g.meta,g.moneda,s.hidden)} ${e(labelCurrency(g.moneda))}</small></div>${progress(g.ahorrado,g.meta)}<div class="group-card-bottom"><div class="avatar-stack">${members.slice(0,4).map(m=>avatar(m.nombre,m.id,'small')).join('')}</div><span>${percent}% de la meta</span></div></a>`;}
export function statCard(label,value,{ic='wallet',caption='',tone=''}={}){return `<article class="stat-card ${e(tone)}"><div class="stat-label">${e(label)}${icon(ic,19)}</div><strong>${e(value)}</strong>${caption?`<small>${e(caption)}</small>`:''}</article>`;}
export function chartSvg(points){
 if(!points?.length)return '';const width=620,height=180,pad=12;
 const values=points.flatMap(p=>[Number(p.saldo),Number(p.con_ingresos_esperados)]).filter(Number.isFinite);
 const min=Math.min(0,...values),max=Math.max(1,...values),span=Math.max(1,max-min);
 const y=v=>height-pad-(Number(v)-min)/span*(height-2*pad);
 const coords=key=>points.map((p,i)=>`${pad+i*(width-2*pad)/Math.max(1,points.length-1)},${y(p[key])}`);
 const base=coords('saldo'),maybe=coords('con_ingresos_esperados');
 return `<div class="projection-chart"><svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Comparacion de dos escenarios financieros; no son ingresos confirmados">${[40,90,140].map(h=>`<line x1="12" x2="608" y1="${h}" y2="${h}" stroke="#343734" stroke-dasharray="3 5"/>`).join('')}<line x1="12" x2="608" y1="${y(0)}" y2="${y(0)}" stroke="#70776e"/><polyline points="${maybe.join(' ')}" fill="none" stroke="#a4a995" stroke-width="2" stroke-dasharray="5 6"/><polyline points="${base.join(' ')}" fill="none" stroke="#24f0b0" stroke-width="3" stroke-linejoin="round"/>${base.map(p=>`<circle cx="${p.split(',')[0]}" cy="${p.split(',')[1]}" r="3" fill="#24f0b0"/>`).join('')}</svg><div class="chart-labels">${points.map(p=>`<span>${e(dayLabel(p.fecha))}</span>`).join('')}</div></div>`;
}
export function backLink(to='inicio',label='Volver'){return `<a class="back-link" href="#${e(to)}">${icon('back',20)}${e(label)}</a>`;}
