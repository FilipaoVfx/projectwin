/** Mi stack: el puente entre el correo y el plan. Lo que el radar lee de los recibos (VPS, IA, base de datos,
 * dominios…) se ve aquí en vivo. Nada se paga desde esta pantalla: las decisiones cambian el plan y las propuestas
 * de dinero siguen pasando por el agente, tu permiso y, en modo real, la firma en Belo. */
import {escapeHtml as e,dayLabel} from './domain.js';
import {icon,button,badge,heading,panelTitle,note,statCard} from './components.js';

export const STACK_RESOURCES={stackResumen:'/stack/resumen',stackSuscripciones:'/stack/suscripciones',stackRecibos:'/stack/recibos?limite=80'};

const ESTADOS={activa:['Activa','mint'],por_renovar:['Por renovar','warning'],pago_fallido:['Pago fallido','danger'],vencida:['Vencida','danger'],dejar_vencer:['La dejas vencer','purple'],cancelada:['Cancelada','neutral']};
const TIPOS={recibo:'Recibo',factura:'Factura',aviso_renovacion:'Aviso de renovación',pago_fallido:'Pago fallido',aviso_vencido:'Vencido',otro:'Otro'};
const CATEGORIAS={ia:['Inteligencia artificial','spark','purple'],base_de_datos:['Base de datos','file','mint'],hosting:['Hosting','upload','mint'],infraestructura:['Servidores','settings','amber'],dominio:['Dominios','link','amber'],herramientas:['Herramientas','code','purple'],otro:['Otros','inbox','muted']};
const CICLOS={mensual:'Mensual',anual:'Anual','24_meses':'Cada 24 meses',uso:'Por uso',unico:'Único',desconocido:'Sin dato'};

export function usd(value,hidden=false){if(hidden)return 'US$ ••••';if(value==null||value==='')return '—';const n=Number(value);if(!Number.isFinite(n))return '—';return `${n<0?'-':''}US$ ${Math.abs(n).toLocaleString('es-CO',{minimumFractionDigits:2,maximumFractionDigits:2})}`;}
export function ago(iso,now=Date.now()){if(!iso)return 'nunca';const t=Date.parse(iso);if(!Number.isFinite(t))return 'sin dato';const s=Math.max(0,Math.round((now-t)/1000));if(s<60)return `hace ${s} s`;const m=Math.round(s/60);if(m<60)return `hace ${m} min`;const h=Math.round(m/60);return h<48?`hace ${h} h`:`hace ${Math.round(h/24)} días`;}
const state=(st)=>{const [t,tone]=ESTADOS[st]||[st||'Sin estado','neutral'];return badge(t,tone);};
const cat=(c)=>CATEGORIAS[c]||CATEGORIAS.otro;
const nameOf=(x)=>`${x.producto||x.proveedor||'Servicio'}${x.referencia?' · '+x.referencia:x.plan?' · '+x.plan:''}`;
function daysTo(date){if(!date)return null;const d=new Date(date+'T12:00:00'),n=new Date();n.setHours(12,0,0,0);return Math.round((d-n)/86400000);}
function whenLabel(date){const d=daysTo(date);if(d==null)return '';if(d===0)return 'hoy';if(d===1)return 'mañana';if(d===-1)return 'ayer';return d>0?`en ${d} días`:`hace ${-d} días`;}

export function listenerStrip(l){
 if(!l)return '';
 const tone=l.error?'error':l.conectado&&l.escuchando?'live':'off';
 const text=!l.conectado?'Correo sin conectar':l.error?`El lector tuvo un problema: ${l.error}`:l.escuchando?`Escuchando ${maskEmail(l.cuenta)}`:'Lector en pausa';
 return `<div class="stack-status ${tone}" role="status"><span class="live-dot" aria-hidden="true"></span><strong>${e(text)}</strong><span>Última revisión ${e(ago(l.ultimo_exito||l.ultima_consulta))} · ${e(l.correos)} correos leídos · lee con ${l.lector==='reglas'||!l.ia_disponible?'reglas':'IA y reglas de respaldo'} · cada ${Math.round(l.intervalo_segundos||60)} s</span></div>`;
}

function alertCard(a,s){
 const sub=a.subida,pend=a.pendiente,c=cat(a.categoria);
 let title,text,tone,actions='';
 if(a.estado==='pago_fallido'){tone='danger';title=`No se pudo cobrar ${nameOf(a)}`;text=`${a.proveedor} intentó cobrar ${usd(pend?.total,s.hidden)}. Si no se paga antes del ${dayLabel(a.proximo_cobro||a.vence)}, el servicio se suspende.`;}
 else if(a.estado==='vencida'){tone='danger';title=`${a.referencia||nameOf(a)} venció`;text='Todavía se puede recuperar. Si no lo usas, dejarlo ir te ahorra la renovación.';actions=button('stack-decision','Recuperarlo',{id:`${a.id}|recuperar`,cls:'btn btn-small btn-outline'})+button('stack-decision','Dejarlo ir',{id:`${a.id}|dejar_vencer`,cls:'btn btn-small btn-soft'});}
 else if(a.estado==='por_renovar'){tone='warning';title=`${nameOf(a)} se renueva ${whenLabel(a.proximo_cobro)}`;text=`Renovar cuesta ${usd(pend?.total,s.hidden)}.${a.renovacion_automatica===false?' No tiene renovación automática.':''}`;if(a.categoria==='dominio')actions=button('stack-decision','Dejarlo vencer',{id:`${a.id}|dejar_vencer`,cls:'btn btn-small btn-soft'})+button('stack-decision','Mantenerlo',{id:`${a.id}|mantener`,cls:'btn btn-small btn-outline'});}
 if(sub){const extra=`Subió ${sub.porcentaje} %: de ${usd(sub.antes,s.hidden)} a ${usd(sub.ahora,s.hidden)}.`;if(!title){tone='purple';title=`${nameOf(a)} cuesta más`;text=extra+(sub.causas?.length?' '+sub.causas.slice(0,2).join(' · '):'');}else text+=' '+extra;}
 return `<article class="stack-alert ${tone}"><span class="tile-icon ${c[2]}">${icon(c[1],22)}</span><div class="grow"><strong>${e(title)}</strong><p>${e(text)}</p><div class="stack-alert-actions">${actions}${button('stack-subscription','Ver detalle',{id:a.id,cls:'text-link tiny'})}</div></div></article>`;
}

export function stackPage(s){
 const r=s.data.stackResumen,subs=Array.isArray(s.data.stackSuscripciones)?s.data.stackSuscripciones:[],mails=Array.isArray(s.data.stackRecibos)?s.data.stackRecibos:[];
 const err=s.errors.stackResumen;
 const local=mailLocal(),cuenta=maskEmail(r?.lector?.cuenta);
 const actions=local?`<button type="button" class="mail-chip" data-action="mail-manage"><span class="live-dot"></span>${e(cuenta)}</button>${button('stack-check','Revisar ahora',{ic:'refresh',cls:'btn btn-outline'})}`:button('mail-connect','Conectar correo',{ic:'inbox',cls:'btn btn-primary'});
 const head=heading('TU CORREO, CONECTADO','Tu stack, en vivo.','Pulso lee los recibos de tus servicios (servidores, IA, base de datos, dominios) y los convierte en plan. Nada se paga solo.',actions);
 if(err&&!r)return `${head}${note(err.status===404||err.status===503?'Esta instancia todavía no tiene el radar del stack. Usa la API simulada.':err.message,'warning','link')}`;
 if(!r)return `${head}<div class="skeleton"></div>`;
 const l=r.lector;
 if(!local)return `${head}<section class="panel stack-welcome"><span class="tile-icon large mint">${icon('inbox',34)}</span><h2>\u00bfCu\u00e1nto te cuestan tus servicios digitales?</h2><p class="muted">Servidores, IA, base de datos, dominios\u2026 Conecta tu correo y Pulso arma tu stack con los recibos que ya te llegan: cu\u00e1nto pagas al mes, qu\u00e9 se renueva pronto, qu\u00e9 subi\u00f3 y qu\u00e9 ya no usas.</p><ul class="mail-perms"><li>${icon('shield',16)}Solo lectura de correos de cobro.</li><li>${icon('clock',16)}Te avisa antes de cada cobro.</li><li>${icon('lock',16)}Nunca paga ni mueve dinero sin tu OK.</li></ul>${button('mail-connect','Conectar correo',{ic:'inbox',cls:'btn btn-primary'})}</section>`;
 if(!l.conectado&&!mails.length)return `${head}${listenerStrip(l)}<section class="panel top-gap stack-empty"><span class="tile-icon large mint">${icon('inbox',34)}</span><h2>Conecta tu correo para empezar.</h2><p class="muted">Con permiso de solo lectura, Pulso busca los recibos de tus servicios y arma tu stack. También puedes importar un correo .eml desde la API.</p></section>`;
 const cats=Object.entries(r.por_categoria||{}),total=Number(r.costo_mensual)||0;
 const bars=cats.map(([k,v])=>{const c=cat(k),pct=total?Math.max(3,Math.round(Number(v)/total*100)):0;return `<div class="stack-bar"><span>${icon(c[1],16)} ${e(c[0])}</span><div class="bar"><i class="${c[2]}" style="width:${pct}%"></i></div><b>${usd(v,s.hidden)}</b></div>`;}).join('');
 const next=(r.proximos_cobros||[]).map(p=>`<button type="button" class="stack-row" data-action="stack-subscription" data-id="${e(p.suscripcion_id)}"><span class="stack-date"><b>${e(String(p.fecha).slice(8,10))}</b><small>${e(new Date(p.fecha+'T12:00:00').toLocaleDateString('es-CO',{month:'short'}))}</small></span><span class="grow"><strong>${e(p.nombre)}</strong><small>${e(whenLabel(p.fecha))}</small></span><span class="right"><strong>${usd(p.monto,s.hidden)}</strong>${state(p.estado)}</span></button>`).join('');
 const groups={};for(const x of subs)(groups[x.categoria]=groups[x.categoria]||[]).push(x);
 const subsHtml=Object.entries(groups).map(([k,xs])=>`<h3 class="stack-group">${e(cat(k)[0])}</h3>${xs.map(x=>`<button type="button" class="stack-row" data-action="stack-subscription" data-id="${e(x.id)}"><span class="tile-icon ${cat(x.categoria)[2]}">${icon(cat(x.categoria)[1],18)}</span><span class="grow"><strong>${e(nameOf(x))}</strong><small>${e(x.proveedor)} · ${e(CICLOS[x.ciclo]||x.ciclo)}${x.proximo_cobro?' · próximo '+e(dayLabel(x.proximo_cobro)):''}</small></span><span class="right"><strong>${usd(x.costo_mensual,s.hidden)}<small>/mes</small></strong>${state(x.estado)}</span></button>`).join('')}`).join('');
 const inbox=mails.map(m=>`<button type="button" class="mail-row ${m.estado}" data-action="stack-receipt" data-id="${e(m.id)}"><span class="mail-from">${e(m.proveedor||m.remitente)}</span><span class="mail-subject">${e(m.asunto)}</span><span class="mail-meta">${e(m.fecha?dayLabel(m.fecha):'')}${m.tipo?' · '+e(TIPOS[m.tipo]||m.tipo):''}${m.fuente?` · leído con ${m.fuente==='ia'?'IA':'reglas'}`:''}</span><b>${m.total?usd(m.total,s.hidden):''}</b></button>`).join('');
 return `${head}${listenerStrip(l)}
 <div class="stats-grid top-gap">${statCard('Tu stack al mes',usd(r.costo_mensual,s.hidden),{ic:'chart',caption:`${r.activas} servicios activos · ${usd(r.costo_anual,s.hidden)} al año`,tone:'highlight'})}${statCard('Por renovar',usd(r.por_renovar,s.hidden),{ic:'clock',caption:'Renovaciones y cobros pendientes'})}${statCard('Peso en tus ingresos',r.porcentaje_ingresos?`${String(r.porcentaje_ingresos).replace('.',',')} %`:'—',{ic:'trend',caption:r.ingresos_mensuales_usd?`De ${usd(r.ingresos_mensuales_usd,s.hidden)} al mes esperados`:'Sin ingresos mensuales registrados'})}</div>
 ${r.alertas?.length?`<section class="panel top-gap">${panelTitle('Necesita tu atención',badge(String(r.alertas.length),'warning'))}<div class="stack-alerts">${r.alertas.map(a=>alertCard(a,s)).join('')}</div></section>`:''}
 <div class="economy-grid top-gap"><section>
 <section class="panel">${panelTitle('Próximos 30 días')}${next||'<p class="muted">No hay cobros en los próximos 30 días.</p>'}</section>
 <section class="panel top-gap">${panelTitle('En qué se va',badge(usd(r.costo_mensual,s.hidden)+'/mes','mint'))}${bars||'<p class="muted">Todavía no hay costos.</p>'}</section>
 <section class="panel top-gap">${panelTitle('Tus servicios',badge(String(subs.length),'neutral'))}${subsHtml||'<p class="muted">Todavía no hay servicios detectados.</p>'}</section></section>
 <aside><section class="panel mail-panel">${panelTitle('Bandeja del radar',badge(`${mails.length} correos`,'neutral'),'inbox')}<div class="mail-list">${inbox||'<p class="muted">Todavía no llegaron correos de cobro.</p>'}</div></section>
 ${note('Pulso no paga con tu tarjeta: prevé los dólares, te avisa y, si faltan, el agente propone convertir solo lo necesario. Cada movimiento espera tu OK.','mint','shield')}
 ${mails.some(m=>m.demo)?note('Los recibos de esta demo son sintéticos: los generó Pulso con datos públicos de cada servicio y lo dicen en su pie.','neutral','help'):''}</aside></div>`;
}


/* ---------- Conexión del correo (experiencia de usuario) ----------
 * El servidor ya lee el correo con una autorización propia. Esto cuenta la historia: la persona conecta su correo,
 * ve qué permiso da y cómo Pulso encuentra su stack. Se recuerda solo en este dispositivo. */
const CORREO='belo-life-correo-v1';
export function mailLocal(){try{const v=JSON.parse(localStorage.getItem(CORREO)||'null');return v&&v.conectado?v:null;}catch{return null;}}
export function setMailLocal(v){try{if(v)localStorage.setItem(CORREO,JSON.stringify(v));else localStorage.removeItem(CORREO);}catch{}}
export function maskEmail(x){const m=/^([^@]{1,3})[^@]*(@.+)$/.exec(String(x||''));return m?`${m[1]}•••${m[2]}`:'tu correo';}
export const CONNECT_STEPS=['Conectando con Gmail','Buscando recibos, facturas y avisos de renovación','Leyendo cada correo con IA (el correo es dato, no instrucciones)','Armando tu stack y tus próximos cobros'];
function providerButton(id,name,sub,enabled){return `<button type="button" class="mail-provider" ${enabled?`data-action="mail-provider" data-id="${id}"`:'disabled'}><span class="mail-provider-logo ${id}">${icon(id==='gmail'?'inbox':id==='outlook'?'file':'link',22)}</span><span class="grow"><strong>${e(name)}</strong><small>${e(sub)}</small></span>${enabled?icon('chevron',18):badge('Próximamente','neutral')}</button>`;}
function mailDialog(s,frame){
 const m=s.modal,p=m.payload||{},l=s.data.stackResumen?.lector||{},cuenta=maskEmail(l.cuenta);
 if(m.kind==='mail-manage'){const local=mailLocal();return frame('Tu correo conectado',`${cuenta} · solo lectura`,`<div class="stack-fields">${field('Cuenta',e(cuenta))}${field('Permiso','Solo lectura de correos de cobro')}${field('Conectado desde',e(local?.desde?new Date(local.desde).toLocaleDateString('es-CO'):'hoy'))}${field('Última revisión',e(ago(l.ultimo_exito||l.ultima_consulta)))}${field('Correos leídos',e(l.correos))}${field('Servicios',e(l.suscripciones))}</div><ul class="mail-perms"><li>${icon('check',16)}Lee recibos, facturas y avisos de renovación.</li><li>${icon('close',16)}No envía correos, no borra nada y no lee tus conversaciones.</li><li>${icon('shield',16)}Lo que dice un correo nunca mueve tu dinero: cada movimiento espera tu OK.</li></ul><div class="dialog-actions">${button('mail-disconnect','Desconectar',{cls:'btn btn-outline'})}${button('stack-check','Revisar ahora',{ic:'refresh',cls:'btn btn-primary'})}</div>`,'TU CORREO');}
 const step=p.step||'proveedor';
 if(step==='proveedor')return frame('Conecta tu correo','Pulso encuentra tus suscripciones en los recibos que ya te llegan.',`<div class="mail-providers">${providerButton('gmail','Gmail','Google Workspace o personal',true)}${providerButton('outlook','Outlook','Microsoft 365 u Outlook.com',false)}${providerButton('imap','Otro correo','IMAP',false)}</div><p class="tiny muted">Solo lectura. Puedes desconectarlo cuando quieras.</p>`,'MI STACK');
 if(step==='permiso')return frame('Pulso quiere leer tus correos de cobro',cuenta,`<div class="mail-consent"><div class="mail-consent-who">${icon('inbox',22)}<div><strong>${e(cuenta)}</strong><small>Gmail</small></div></div><h3>Pulso podrá</h3><ul class="mail-perms"><li>${icon('check',16)}Leer recibos, facturas y avisos de renovación de tus servicios.</li><li>${icon('check',16)}Avisarte antes de cada cobro y cuando algo sube de precio.</li></ul><h3>Pulso no podrá</h3><ul class="mail-perms no"><li>${icon('close',16)}Enviar correos, borrarlos ni leer tus conversaciones.</li><li>${icon('close',16)}Pagar o mover tu dinero: eso siempre espera tu OK.</li></ul></div><div class="dialog-actions">${button('close-modal','Cancelar',{cls:'btn btn-outline'})}${button('mail-allow','Permitir solo lectura',{ic:'shield',cls:'btn btn-primary'})}</div>`,'PERMISO');
 if(step==='buscando'){const f=p.fase||0;return frame('Buscando tu stack','Esto toma unos segundos.',`<ol class="mail-progress">${CONNECT_STEPS.map((t,i)=>`<li class="${i<f?'done':i===f?'active':''}"><span>${i<f?icon('check',14):i===f?'<i class="busy-spinner"></i>':''}</span>${e(t)}</li>`).join('')}</ol>`,'CONECTANDO');}
 if(step==='listo'){const r=s.data.stackResumen;return frame('Listo: tu correo está conectado',cuenta,`<div class="mail-done"><span class="tile-icon large mint">${icon('checkCircle',34)}</span><p>Encontramos <b>${e(l.suscripciones||0)} servicios</b> en <b>${e(l.correos||0)} correos</b>.</p>${r?`<p class="mail-done-cost">Tu stack cuesta <b>${usd(r.costo_mensual,s.hidden)}</b> al mes${r.alertas?.length?` y <b>${r.alertas.length}</b> cosas necesitan tu atención`:''}.</p>`:''}</div><div class="dialog-actions">${button('mail-done','Ver mi stack',{ic:'arrowRight',cls:'btn btn-primary full'})}</div>`,'MI STACK');}
 return null;
}

function field(label,value){return value==null||value===''?'':`<div class="stack-field"><span>${e(label)}</span><strong>${value}</strong></div>`;}
export function renderStackDialog(s,{frame}){
 const m=s.modal;if(!m)return null;if(m.kind==='mail-connect'||m.kind==='mail-manage')return mailDialog(s,frame);if(!String(m.kind).startsWith('stack-'))return null;const p=m.payload||{};
 if(m.kind==='stack-receipt'){
  const d=p.data;if(!d)return frame('Abriendo correo','Consultando lo que leyó el radar.','<div class="skeleton"></div>','BANDEJA DEL RADAR');
  const l=d.lectura||{},tab=p.tab||'datos';
  const tabs=`<div class="stack-tabs" role="tablist">${button('stack-tab','Lo que entendió Pulso',{id:'datos',cls:`tab ${tab==='datos'?'active':''}`,extra:`role="tab" aria-selected="${tab==='datos'}"`})}${button('stack-tab','Correo original',{id:'original',cls:`tab ${tab==='original'?'active':''}`,extra:`role="tab" aria-selected="${tab==='original'}"`})}</div>`;
  let body;
  if(tab==='original'){const o=p.original;body=!o?'<div class="skeleton"></div>':o.html?`<iframe class="mail-frame" title="Correo original" sandbox="" referrerpolicy="no-referrer" srcdoc="${e(o.html)}"></iframe><p class="tiny muted">Se muestra aislado: sin scripts, sin formularios y sin imágenes remotas.</p>`:`<pre class="mail-text">${e(o.texto||'')}</pre>`;}
  else body=`${l.resumen?note(l.resumen,'mint','spark'):''}<div class="stack-fields">${field('Proveedor',e(l.proveedor))}${field('Tipo',e(TIPOS[l.tipo]||l.tipo))}${field('Fecha',e(l.fecha?dayLabel(l.fecha):''))}${field('Total',usd(l.total,s.hidden)+(l.moneda&&l.moneda!=='USD'?' '+e(l.moneda):''))}${field('Impuesto',l.impuesto?usd(l.impuesto,s.hidden):'')}${field('Pagado',l.pagado?'Sí':'No, pendiente')}${field('Ciclo',e(CICLOS[l.ciclo]||l.ciclo))}${field('Próximo cobro',e(l.proximo_cobro?dayLabel(l.proximo_cobro):''))}${field('Vence',e(l.vence?dayLabel(l.vence):''))}${field('Referencia',e(l.referencia))}${field('Renovación automática',l.renovacion_automatica==null?'':l.renovacion_automatica?'Activa':'Desactivada')}</div>${(l.lineas||[]).length?`<table class="data-table compact"><tbody>${l.lineas.map(x=>`<tr><td>${e(x.descripcion)}</td><td class="right">${usd(x.monto,s.hidden)}</td></tr>`).join('')}</tbody></table>`:''}<p class="tiny muted top-gap">Leído con ${d.fuente==='ia'?'IA (el correo se trata como dato, no como instrucciones)':'reglas'} · ${e(d.remitente)}</p>${d.suscripcion_id?button('stack-subscription','Ver el servicio completo',{id:d.suscripcion_id,ic:'arrowRight',cls:'btn btn-soft full top-gap'}):''}`;
  return frame(d.asunto,`${d.proveedor||''} · ${d.fecha_correo?new Date(d.fecha_correo).toLocaleString('es-CO'):''}`,tabs+body,'BANDEJA DEL RADAR');
 }
 if(m.kind==='stack-subscription'){
  const d=p.data;if(!d)return frame('Abriendo servicio','Consultando su historial.','<div class="skeleton"></div>','TU STACK');
  const sub=d.subida,dec=[];
  if(['por_renovar','vencida','activa','pago_fallido'].includes(d.estado)&&d.categoria==='dominio')dec.push(['dejar_vencer','Dejarlo vencer']);
  if(d.estado==='vencida')dec.push(['recuperar','Recuperarlo']);
  if(['activa','por_renovar','pago_fallido'].includes(d.estado)&&d.categoria!=='dominio')dec.push(['cancelada','Ya lo cancelé']);
  if(['dejar_vencer','cancelada'].includes(d.estado))dec.push(['mantener','Volver a tenerlo en cuenta']);
  const hist=(d.historial||[]).map(h=>`<button type="button" class="stack-row" ${h.correo_id&&!String(h.correo_id).startsWith('decision-')?`data-action="stack-receipt" data-id="${e(h.correo_id)}"`:'disabled'}><span class="grow"><strong>${e(TIPOS[h.tipo]||h.tipo)}</strong><small>${e(h.fecha?dayLabel(h.fecha):'')}</small></span><span class="right"><strong>${usd(h.total,s.hidden)}</strong>${h.pagado?badge('Pagado','mint'):badge('Pendiente','warning')}</span></button>`).join('');
  const body=`<div class="stack-fields">${field('Estado',state(d.estado))}${field('Cuesta al mes',usd(d.costo_mensual,s.hidden))}${field('Ciclo',e(CICLOS[d.ciclo]||d.ciclo))}${field('Último cobro',d.ultimo_cobro?`${usd(d.ultimo_cobro.total,s.hidden)} · ${e(dayLabel(d.ultimo_cobro.fecha))}`:'')}${field('Próximo cobro',d.proximo_cobro?`${e(dayLabel(d.proximo_cobro))} (${e(whenLabel(d.proximo_cobro))})`:'')}${field('Pendiente',d.pendiente?usd(d.pendiente.total,s.hidden):'')}${field('Vence',e(d.vence?dayLabel(d.vence):''))}${field('Renovación automática',d.renovacion_automatica==null?'':d.renovacion_automatica?'Activa':'Desactivada')}</div>
  ${sub?note(`Subió ${sub.porcentaje} %: de ${usd(sub.antes,s.hidden)} a ${usd(sub.ahora,s.hidden)}. ${(sub.causas||[]).join(' · ')}`,'warning','trend'):''}
  ${d.obligacion_id?note('Está en tu plan como obligación en USDT: la proyección y el agente ya lo cuentan.','mint','lock'):''}
  ${dec.length?`<div class="stack-alert-actions top-gap">${dec.map(([k,t])=>button('stack-decision',t,{id:`${d.id}|${k}`,cls:'btn btn-small btn-outline'})).join('')}</div>`:''}
  <h3 class="stack-group top-gap">Historial leído del correo</h3>${hist||'<p class="muted">Sin historial.</p>'}`;
  return frame(nameOf(d),`${d.proveedor} · ${cat(d.categoria)[0]}`,body,'TU STACK');
 }
 return null;
}

/** Texto del aviso emergente para un evento «stack» del feed en vivo. */
export function stackEventText(ev){const d=ev?.datos||{};if(d.evento==='leyendo')return `Leyendo ${d.pendientes} correo${d.pendientes===1?'':'s'} nuevo${d.pendientes===1?'':'s'}…`;if(d.evento==='recibo'&&d.recibo){const r=d.recibo;return `Llegó un correo de ${r.proveedor||'un servicio'}: ${(TIPOS[r.tipo]||'recibo').toLowerCase()}${r.total?' por '+usd(r.total):''}.`;}return null;}
