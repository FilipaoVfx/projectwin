import {NotificationQueue,notificationItems,renderNotification} from './notifications.js';
import {initialConnection,isProxyConnection} from './connection.js';
import {LiveFeed,liveLabel} from './live.js';
import {currencyForPulso,linkEventsToObligations} from './pulso.js';
import {Gateway,ApiError,ROUTES} from './api.js';
import {confirmBookEntry,acceptReviewedRecommendation} from './pulso-flows.js';
import {escapeHtml as e,uid,toUnits,quoteFingerprint,safeUrl,money} from './domain.js';
import {icon,button,avatar,note,list} from './components.js';
import {homePage,fundsPage,rechargePage,activityPage} from './pages/home.js';
import {agentPage} from './pages/agent.js';
import {groupsPage,groupDetailPage} from './pages/groups.js';
import {economyPage,inflationPage} from './pages/economy.js';
import {capturePage} from './pages/capture.js';
import {morePage} from './pages/more.js';
import {renderDialog} from './dialogs.js';
import {iniciarPWA,instalar,instalada} from './pwa.js';
import {versionChip,revisarVersion,actualizar} from './version.js';
import {natilleraPage,NATILLERA_RESOURCES} from './natillera.js';
import {ANALISIS_RESOURCES} from './analisis.js';
import {stackPage,STACK_RESOURCES,stackEventText,mailLocal,setMailLocal,CONNECT_STEPS} from './stack.js';

const config=window.BELO_CONFIG||{};
const initial=initialConnection(config,null);
const api=new Gateway({mode:initial.mode,base:initial.base,timeout:config.timeout||20000});
const state={mode:api.mode,apiBase:api.base,data:{},errors:{},route:'inicio',routeId:null,loading:true,busy:false,modal:null,hidden:false,chat:[],agentTab:'pendientes',activityFilter:'todos',selectedFile:null,captureResult:null,scenario:null,scenarioAmount:'700000',recordedCaptures:[],connectionReport:'',conversationId:null,inviteToken:null,liveStatus:'idle',hasApiKey:false,serverCredential:false,localProxy:false,upstreamApi:'',deployedBase:config.apiBase,uncertainty:api.pendingWrite?'Hay una solicitud con resultado incierto. Revisa los registros antes de volver a escribir.':''};
const resources={salud:'/salud',perfil:'/cuenta/perfil',saldos:'/cuenta/saldos',operaciones:'/operaciones',contactos:'/cuenta/contactos',movimientos:'/cuenta/movimientos',grupos:'/grupos',metas:'/economia/metas',invitaciones:'/grupos/invitaciones',economia:'/economia/resumen',proyeccion:'/economia/proyeccion',eventos:'/economia/eventos',obligaciones:'/economia/obligaciones',ingresos:'/economia/ingresos-esperados',agente:'/agente/estado',permisos:'/agente/permisos',auditoria:'/agente/auditoria',cesta:'/consumo/cesta',inflacion:'/consumo/inflacion',facturas:'/consumo/facturas'};
resources.recomendaciones='/agente/recomendaciones';Object.assign(resources,STACK_RESOURCES,NATILLERA_RESOURCES,ANALISIS_RESOURCES);
const routeResources={natillera:['natilleras'],stack:['stackResumen','stackSuscripciones','stackRecibos'],inicio:['economia','grupos','eventos','movimientos','agente','stackResumen','pulsoHoy','analisis'],fondos:['economia','metas'],recargar:[],actividad:['movimientos'],agente:['agente','permisos','auditoria','grupos','recomendaciones'],grupos:['grupos','metas','invitaciones'],grupo:['grupos','metas','economia'],economia:['economia','proyeccion','eventos','obligaciones','ingresos'],inflacion:['cesta','inflacion'],captura:['facturas'],mas:[]};
const navItems=[['inicio','home','Inicio'],['fondos','wallet','Fondos'],['agente','spark','Mi agente'],['grupos','users','Alcanc\u00edas'],['economia','chart','Mi econom\u00eda'],['stack','inbox','Mi stack'],['natillera','pig','Parche'],['captura','camera','Captura inteligente'],['inflacion','receipt','Mi cesta'],['mas','dots','M\u00e1s']];
let epoch=0,toastTimer,previousFocus=null,drawnModalKey=null,activeLoads=0,dirtyForm=false,feed=null,refreshQueued=false,refreshTimer=null;
const notices=new NotificationQueue();
const noticeRoot=document.querySelector('#notification-root');
function updateNotifications(){
 if(state.errors.salud||state.errors.perfil){notices.clear();noticeRoot.innerHTML='';return;}
 if(!state.data.perfil)return;
 const rows=notificationItems(list(state,'operaciones'),list(state,'recomendaciones'));
 state.notificationItems=rows;notices.update(rows);drawNotifications();
}
let noticeTimer=null;
function drawNotifications(){
 // Un solo aviso a la vez, y nunca encima de un diálogo ni en la pantalla del agente (ahí ya está la lista).
 const quiet=!!state.modal||state.route==='agente';const top=quiet?null:notices.items[0];
 noticeRoot.innerHTML=top?renderNotification(top):'';clearTimeout(noticeTimer);
 // Se oculta solo a los 12 s; sigue en la campana.
 if(top)noticeTimer=setTimeout(()=>{notices.dismiss(top.key);drawNotifications();},12000);
}
const app=document.querySelector('#app'),modalRoot=document.querySelector('#modal-root'),toastRoot=document.querySelector('#toast-root');
function routeFromHash(){const [hash,query='']=location.hash.replace(/^#\/?/,'').split('?');const [route,id]=hash.split('/').map(decodeURIComponent);state.route=routeResources[route]?route:'inicio';state.routeId=id||null;state.inviteToken=new URLSearchParams(query).get('invitar');}
function selectedNav(){return state.route==='grupo'?'grupos':state.route==='actividad'?'fondos':state.route==='recargar'?'fondos':state.route;}
function hydrateOperation(op){if(!op||typeof op!=='object')return op;if(!op.riesgo){const contacts=list(state,'contactos'),dest=op.solicitud?.destino||op.cotizacion?.entra?.destino;const unknown=op.tipo==='transferencia'&&dest&&!contacts.some(c=>c.belotag===dest||c.nickname===dest);return {...op,riesgo:{nivel:unknown?'alto':'bajo',motivos:unknown?['El destinatario no aparece entre los contactos consultados. Se requiere revisi\u00f3n humana.']:[],fuente:'interfaz'}};}return op;}
function replaceOperation(raw){const op=hydrateOperation(raw);const rows=list(state,'operaciones');const i=rows.findIndex(o=>o.id===op.id);state.data.operaciones=i<0?[op,...rows]:rows.map(o=>o.id===op.id?op:o);return op;}
function ensureOperation(result){const op=result?.operacion||result;if(!op?.id||!op?.estado)throw new ApiError('El backend no devolvi\u00f3 una operaci\u00f3n revisable. Consulta la actividad antes de repetir la solicitud.',502,'',true);return replaceOperation(op);}

function syncConnectionMeta(){
 state.localProxy=isProxyConnection(config,api.base,location.href);
 state.serverCredential=state.localProxy&&!!config.serverCredential;
 state.upstreamApi=state.localProxy?config.upstreamApi:api.base;
 state.hasApiKey=!!api.apiKey;state.deployedBase=config.apiBase;
}
function setLiveStatus(status){state.liveStatus=status;const el=document.querySelector('#live-status');if(el)el.textContent=liveLabel(status);}
function resetLive(){feed?.stop();feed=null;setLiveStatus('idle');refreshQueued=false;if(refreshTimer)clearTimeout(refreshTimer);refreshTimer=null;}
function syncLive(){
 if(state.mode!=='api'||config.eventsEnabled===false||document.hidden||!state.data.perfil||state.errors.perfil||state.errors.salud)return;
 if(['auth-required','unavailable'].includes(state.liveStatus))return;
 if(!feed)feed=new LiveFeed({request:(p,o)=>api.request(p,o),onEvents:events=>{const llegaron=events.filter(ev=>ev?.tipo==='stack'&&ev.datos?.evento==='recibo');if(llegaron.length&&mailLocal())toast(llegaron.length===1?stackEventText(llegaron[0]):`Llegaron ${llegaron.length} recibos nuevos de tus servicios.`);queueRefresh();},onStatus:setLiveStatus,wait:config.eventWait||25});
 if(!feed.running)void feed.start();
}
function interactionProtected(){return document.hidden||state.busy||!!state.modal||dirtyForm||['INPUT','TEXTAREA','SELECT'].includes(document.activeElement?.tagName);}
function queueRefresh(){refreshQueued=true;if(!refreshTimer)refreshTimer=setTimeout(flushRefresh,350);}
async function flushRefresh(){
 refreshTimer=null;if(!refreshQueued||state.mode!=='api')return;
 if(interactionProtected()||activeLoads){refreshTimer=setTimeout(flushRefresh,1000);return;}
 refreshQueued=false;await load([],true);
}
async function load(extra=[],background=false){activeLoads++;try{return await loadData(extra,background);}finally{activeLoads--;}}
async function loadData(extra=[],background=false){const ticket=++epoch;
 try{const h=await api.request('/salud');if(ticket!==epoch)return;state.data.salud=h;delete state.errors.salud;state.connectionReport=state.mode==='demo'?'Demo local lista: no se conecta con dinero real.':`Servidor accesible. Entorno: ${h.modo}. ${h.modo==='real'?'Solo lectura.':'Las operaciones esperan tu permiso.'}`;}
 catch(error){if(ticket!==epoch)return;if(background&&interactionProtected()){queueRefresh();return;}state.errors.salud=error;state.connectionReport=error.message;state.loading=false;updateNotifications();render();return;}
 const keys=[...new Set(['perfil','saldos','operaciones','contactos','recomendaciones',...(routeResources[state.route]||[]),...extra])].filter(key=>state.mode==='demo'?key!=='recomendaciones':key!=='invitaciones');
 const results=await Promise.all(keys.map(async key=>{try{return [key,await api.request(resources[key]),null];}catch(err){return [key,null,err];}}));
 if(ticket!==epoch)return;if(background&&interactionProtected()){queueRefresh();return;}
 for(const [key,value,error] of results){if(error){state.errors[key]=error;delete state.data[key];}else {state.data[key]=value;delete state.errors[key];}}
 if(state.mode==='api'&&state.route==='grupo'&&state.routeId){try{const g=await api.request(`/grupos/${encodeURIComponent(state.routeId)}`);if(ticket!==epoch)return;state.data.grupos=[...(state.data.grupos||[]).filter(x=>x.id!==g.id),g];}catch(error){state.errors.grupos=error;}}
 if(state.mode==='api'&&state.route==='natillera'){const nid=state.data.natilleras?.[0]?.id;state.data.natilleraResumen=null;if(nid){try{const r=await api.request(`/natilleras/${encodeURIComponent(nid)}/resumen`);if(ticket!==epoch)return;state.data.natilleraResumen=r;}catch{}}}
 if(state.mode==='api'&&state.data.eventos&&state.data.obligaciones)state.data.eventos=linkEventsToObligations(state.data.eventos,state.data.obligaciones);
 if(state.errors.perfil)state.connectionReport='Servidor accesible, pero no se pudo leer la cuenta: '+state.errors.perfil.message;
 if(Array.isArray(state.data.operaciones))state.data.operaciones=state.data.operaciones.map(hydrateOperation);
 if(state.mode==='demo')state.chat=api.demo.user.chat;
 syncConnectionMeta();
 if(state.errors.perfil?.status===401)setLiveStatus('auth-required');
 state.loading=false;updateNotifications();render();syncLive();
}
function navLabel(){return navItems.find(n=>n[0]===selectedNav())?.[2]||'Mi espacio';}
function shell(content){const profile=state.data.perfil,active=selectedNav(),pending=state.errors.salud||state.errors.perfil?0:notificationItems(list(state,'operaciones'),list(state,'recomendaciones')).length;const demo=state.mode==='demo',health=state.data.salud;const mode=demo?'Demo local \u00b7 sin dinero real':health?.modo==='simulado'?'API simulada':health?.modo==='real'?'API real \u00b7 solo lectura':'API sin verificar';const personas=demo?api.demo.personas():[];
 const select=demo?`<select class="profile-select" data-control="persona" aria-label="Cambiar cuenta de demostraci\u00f3n" ${state.busy?'disabled':''}>${personas.map(p=>`<option value="${e(p.id)}" ${p.id===api.demo.data.active?'selected':''}>${e(p.nombre)} \u00b7 demo</option>`).join('')}</select>`:`<span class="tiny">${e(profile?.nombre||'Mi cuenta')}</span>`;
 return `<div class="app-layout" data-mode="${state.mode}"><aside class="sidebar"><a href="#inicio" class="brand" aria-label="Belo Life, inicio"><span class="brand-word">belo<b>.</b></span><span class="brand-life">life</span></a><p class="sidebar-label">TU ESPACIO</p><nav aria-label="Navegaci\u00f3n principal">${navItems.map(([r,ic,label])=>`<a href="#${r}" class="nav-item ${active===r?'active':''}" ${active===r?'aria-current="page"':''}>${icon(ic,20)}<span>${label}</span>${r==='agente'&&pending?`<b class="nav-counter">${pending}</b>`:''}</a>`).join('')}</nav><div class="sidebar-bottom"><div class="sidebar-promise">${icon('shield',24)}<strong>Tu dinero no se mueve solo.</strong>El agente propone.<br>T\u00fa tienes la \u00faltima palabra.</div><p class="sidebar-legal">Hackathon 30X \u00b7 Makers<br>Prototipo independiente.<br>No es la app oficial de Belo.</p></div></aside>
 <header class="topbar"><div class="breadcrumb"><span>Mi espacio</span>${icon('chevron',12)}<b>${e(navLabel())}</b></div><a href="#inicio" class="header-mobile-brand">${avatar(profile?.nombre||'T',profile?.id||'') }<span class="header-handle">${profile?.belotag?'$'+e(profile.belotag):'belo life.'}</span></a><div class="topbar-tools"><span class="mode-badge ${!demo&&health?.modo!=='simulado'?'warning':''}">${e(mode)}</span>${button('help','',{ic:'help',cls:'icon-button',extra:'aria-label="Acerca de este prototipo"'})}<button type="button" class="icon-button" data-action="notifications" aria-label="Notificaciones y aprobaciones">${icon('bell',22)}${pending?`<span class="notification-count">${pending>99?'99+':pending}</span>`:''}</button><div class="profile-control">${avatar(profile?.nombre||'T',profile?.id||'')}${select}</div></div></header><div class="mobile-mode-strip" style="display:none"><span class="mode-badge ${!demo&&health?.modo!=='simulado'?'warning':''}">${e(mode)}</span>${select}</div>
 ${state.uncertainty?`<div class="api-status-strip">${icon('warning',15)} ${e(state.uncertainty)} <a href="#actividad">Revisar actividad</a> ${button('review-uncertainty','Resolver verificaci\u00f3n',{cls:'text-link'})}</div>`:''}
 <main class="screen" id="main-content" tabindex="-1">${(state.errors.salud||state.errors.perfil)?`<div class="screen-connection-error">${note((state.errors.salud||state.errors.perfil).message,'warning','link')}${button('refresh','Reintentar',{cls:'btn btn-outline top-gap'})}</div>`:''}${content}</main><footer class="app-footer"><span>Belo Life \u00b7 Tu vida, tu dinero, tus decisiones.</span><span>Prototipo de hackathon \u00b7 ${demo?'Datos sint\u00e9ticos':'Estado recibido de API'}</span>${versionChip()}</footer>
 <nav class="bottom-nav" aria-label="Navegaci\u00f3n m\u00f3vil">${[['inicio','home','Inicio'],['fondos','wallet','Fondos'],['agente','spark','Mi agente'],['grupos','users','En grupo'],['mas','plus','M\u00e1s']].map(([r,ic,l])=>`<a href="#${r}" class="${r===active?'active':''} ${r==='agente'?'agent-nav':''}" ${active===r?'aria-current="page"':''}>${r==='agente'?`<span>${icon(ic,27)}</span>`:icon(ic,24)}<small>${l}</small></a>`).join('')}</nav></div>`;
}
function render(){const pages={inicio:homePage,fondos:fundsPage,recargar:rechargePage,actividad:activityPage,agente:agentPage,grupos:groupsPage,grupo:()=>groupDetailPage(state,state.routeId),economia:economyPage,inflacion:inflationPage,captura:capturePage,stack:stackPage,natillera:natilleraPage,mas:morePage};
 const html=state.loading?'<p class="loading-caption">Preparando tu espacio...</p><div class="skeleton"></div><div class="two-cards"><div class="skeleton"></div><div class="skeleton"></div></div>':(pages[state.route]||homePage)(state);
 app.innerHTML=shell(html);drawModal();const chat=document.querySelector('#chat-messages');if(chat&&state.agentTab==='chat')chat.scrollTop=chat.scrollHeight;
}
function drawModal(force=false){const key=state.modal?.requestKey||null;if(force||key!==drawnModalKey||!state.modal){modalRoot.innerHTML=renderDialog(state);drawnModalKey=key;}document.body.classList.toggle('dialog-open',!!state.modal);app.inert=!!state.modal;noticeRoot.inert=!!state.modal;}
function openModal(kind,payload={},op=null){previousFocus=document.activeElement;state.modal={kind,payload,op,requestKey:uid('request'),fingerprint:op?quoteFingerprint(op):null};drawModal();drawNotifications();const key=state.modal.requestKey;requestAnimationFrame(()=>{if(state.modal?.requestKey!==key||modalRoot.contains(document.activeElement))return;const el=modalRoot.querySelector('input:not([type="checkbox"]),textarea,select')||modalRoot.querySelector('.dialog');el?.focus();});}
function closeModal(){if(state.busy)return;state.modal=null;drawModal();drawNotifications();if(previousFocus?.isConnected)previousFocus.focus();}
function toast(text,error=false){clearTimeout(toastTimer);toastRoot.innerHTML=`<div class="toast ${error?'error':''}" role="${error?'alert':'status'}">${icon(error?'warning':'checkCircle',21)}<span>${e(text)}</span>${button('close-toast','',{ic:'close',cls:'',extra:'aria-label="Cerrar aviso"'})}</div>`;toastTimer=setTimeout(()=>toastRoot.innerHTML='',error?11000:6500);}
async function perform(fn,form=null){if(state.busy)return;state.busy=true;document.querySelectorAll('[data-control="persona"]').forEach(el=>el.disabled=true);const buttons=form?[...form.querySelectorAll('button')]:[];buttons.forEach(b=>b.disabled=true);const submit=form?.querySelector('button[type="submit"]');let succeeded=false;let original;if(submit){original=submit.innerHTML;submit.innerHTML='<span class="busy-spinner"></span><span>Procesando...</span>';}
 const feedback=modalRoot.querySelector('#modal-feedback');if(feedback)feedback.textContent='';
 try{await fn();succeeded=true;}catch(error){toast(error.message||'No se pudo completar la solicitud.',true);const current=modalRoot.querySelector('#modal-feedback');if(current)current.textContent=error.message;if(error.uncertain){if(state.mode==='api'&&!api.pendingWrite)api.markUncertainWrite(error.path||'/operaciones');state.uncertainty='Resultado de solicitud incierto. No la repitas sin comprobar la actividad.';render();const box=modalRoot.querySelector('#modal-feedback');if(box)box.textContent=error.message;}}
 finally{state.busy=false;if(succeeded&&form)dirtyForm=false;document.querySelectorAll('[data-control="persona"]').forEach(el=>el.disabled=false);buttons.forEach(b=>{if(b.isConnected)b.disabled=false;});if(submit?.isConnected)submit.innerHTML=original;}
}
function amount(value,cur='COLt'){const text=String(value||'').trim().replace(',','.');if(toUnits(text,cur)<=0n)throw new Error('El monto debe ser mayor que cero.');return text;}
function navigate(route){location.hash=route;if(state.route===route)render();}
async function openOperation(id){const cached=list(state,'operaciones').find(o=>o.id===id);openModal('operation',{},cached);const requestKey=state.modal.requestKey;const fresh=ensureOperation(await api.request(`/operaciones/${encodeURIComponent(id)}`));if(state.modal?.kind==='operation'&&state.modal.requestKey===requestKey){state.modal={kind:'operation',payload:{},op:fresh,requestKey:uid('request'),fingerprint:quoteFingerprint(fresh)};drawModal();}}
async function afterProposal(result){const op=ensureOperation(result);await load(['operaciones','grupos','economia']);openModal('operation',{},op);toast(op.estado==='bloqueada'?'La propuesta fue bloqueada por tus reglas.':'Propuesta creada. A\u00fan no se ha movido ni asignado dinero.');}
async function syncOperation(id){const fresh=ensureOperation(await api.request(`/operaciones/${encodeURIComponent(id)}`));await load();if(state.modal?.kind==='operation'){state.modal.op=fresh;state.modal.fingerprint=quoteFingerprint(fresh);drawModal(true);}return fresh;}
async function chatMessage(text){
 state.chat=[...state.chat,{rol:'usuario',texto:text}];render();
 const r=await api.request('/agente/conversar',{method:'POST',body:{mensaje:text,...(state.conversationId?{conversacion_id:state.conversationId}:{})},idempotencyKey:uid('chat')});
 if(typeof r?.respuesta!=='string')throw new Error('El backend no devolvio una respuesta del agente.');
 state.conversationId=r.conversacion_id||state.conversationId;
 if(state.mode==='demo')state.chat=api.demo.user.chat;else state.chat=[...state.chat,{rol:'asistente',texto:r.respuesta,acciones:r.acciones_sugeridas||[],fuente:r.fuente}];
 await load(['operaciones']);render();
}
async function handleAction(action,el){const id=el.dataset.id;
 if(action==='dismiss-notification'){notices.dismiss(id);drawNotifications();return;}
 if(el.closest('#notification-root')&&['operation','review-recommendation'].includes(action)&&!state.busy){for(const n of notices.items.filter(n=>n.id===id&&n.action===action))notices.dismiss(n.key);drawNotifications();}
 if(action==='close-toast'){toastRoot.innerHTML='';return;}
 if(action==='app-update'){await actualizar();return;}
 if(action==='install-app'){if(instalada()){toast('Ya est\u00e1s usando Belo Life instalada.');return;}if(await instalar())return;openModal('install-help');return;}
 if(action==='analisis-ver'){openModal('analisis');return;}
 if(action==='mail-connect'){openModal('mail-connect',{step:'proveedor'});return;}
 if(action==='mail-manage'){openModal('mail-manage');return;}
 if(action==='mail-provider'&&state.modal?.kind==='mail-connect'){state.modal.payload={...state.modal.payload,step:'permiso',proveedor:id};drawModal(true);return;}
 if(action==='mail-allow'&&state.modal?.kind==='mail-connect'){const key=state.modal.requestKey;state.modal.payload={...state.modal.payload,step:'buscando',fase:0};drawModal(true);
  // La revisión real corre de fondo; los pasos cuentan lo que pasa.
  const revision=api.request('/stack/lector/revisar',{method:'POST',body:{}}).catch(()=>null);
  for(let f=1;f<=CONNECT_STEPS.length;f++){await new Promise(ok=>setTimeout(ok,f===CONNECT_STEPS.length?700:1100));if(state.modal?.requestKey!==key)return;state.modal.payload={...state.modal.payload,fase:f};drawModal(true);}
  await revision;await load(['stackResumen']);if(state.modal?.requestKey!==key)return;state.modal.payload={...state.modal.payload,step:'listo'};drawModal(true);return;}
 if(action==='mail-done'){setMailLocal({conectado:true,proveedor:'gmail',desde:new Date().toISOString()});state.modal=null;drawModal();render();void load();toast('Tu correo qued\u00f3 conectado. Te aviso cuando llegue algo nuevo.');return;}
 if(action==='mail-disconnect'){setMailLocal(null);state.modal=null;drawModal();render();toast('Correo desconectado en este dispositivo.');return;}
 if(action==='stack-tab'&&state.modal?.kind==='stack-receipt'){state.modal.payload={...state.modal.payload,tab:id};drawModal(true);if(id==='original'&&!state.modal.payload.original){const key=state.modal.requestKey,rid=state.modal.payload.id;try{const o=await api.request(`/stack/recibos/${encodeURIComponent(rid)}/original`);if(state.modal?.requestKey===key){state.modal.payload={...state.modal.payload,original:o};drawModal(true);}}catch(error){toast(error.message,true);}}return;}
 if(action==='stack-receipt'||action==='stack-subscription'){const kind=action,path=kind==='stack-receipt'?`/stack/recibos/${encodeURIComponent(id)}`:`/stack/suscripciones/${encodeURIComponent(id)}`;if(state.modal)state.modal=null;openModal(kind,{id});const key=state.modal.requestKey;try{const d=await api.request(path);if(state.modal?.requestKey===key){state.modal.payload={...state.modal.payload,data:d};drawModal(true);}}catch(error){closeModal();toast(error.message,true);}return;}
 if(action==='close-modal'){closeModal();return;}
 if(state.busy)return;
 if(action==='toggle-balance'){state.hidden=!state.hidden;render();return;}
 if(action==='help'||action==='notifications'){openModal(action);return;}
 if(action==='scope'){openModal('scope',{title:id});return;}
 if(action==='capture-open'){navigate('captura');return;}
 if(action==='transfer'||action==='exchange'||action==='new-group'||action==='new-goal'){openModal(action);return;}
 if(action==='deposit'){openModal('deposit',{currency:el.dataset.currency||'COLt'});return;}
 if(action==='contribute'||action==='contribute-personal'||action==='invite'){openModal(action,{id});return;}
 if(action==='manual-receipt'){openModal('manual-receipt');return;}
 if(action==='seed-api'){openModal('seed-api');return;}
 if(action==='new-income'){openModal('income');return;}
 if(action==='accept-invite'&&state.mode==='api'){openModal('accept-token',{id,token:state.inviteToken||''});return;}
 if(action==='review-recommendation'){const r=list(state,'recomendaciones').find(x=>x.id===id);if(r)openModal('recommendation',{recommendation:r});return;}
 if(action==='receipt-obligation'){const f=state.captureResult?.factura||state.captureResult;if(f)openModal('obligation',{title:f.emisor||f.establecimiento,amount:f.total,date:f.vencimiento||f.fecha,currency:f.moneda,review:true,sourceId:'invoice-'+f.id});return;}
 if(action==='capture-fact'){const r=state.captureResult,f=r?.hechos?.[Number(id)];if(!f)return;const sourceId=`${r.id}:${id}`;if(state.recordedCaptures.includes(sourceId)){toast('Este hecho ya fue registrado.');return;}const kind=f.tipo==='obligacion_nueva'?'obligation':f.tipo==='ingreso_esperado'?'income':f.tipo==='meta'?'new-goal':'event';openModal(kind,{title:f.nombre||f.descripcion,amount:f.monto,date:f.fecha,currency:f.moneda,recurrence:f.recurrencia,type:f.tipo==='gasto'?'gasto':'nota',review:true,sourceId});return;}
 if(action==='chat-action'){const [mi,ai]=id.split(':').map(Number),a=state.chat[mi]?.acciones?.[ai],b=a?.cuerpo;if(!a||!b)return;const known={'POST /economia/obligaciones':'obligation','POST /economia/ingresos-esperados':'income','POST /economia/metas':'new-goal','POST /economia/eventos':'event'};const kind=known[a.endpoint];if(!kind){toast('Esta sugerencia requiere una revision manual. Usa el formulario correspondiente; no ejecutamos endpoints indicados por la IA.',true);return;}openModal(kind,{title:b.nombre||b.descripcion,amount:b.monto||b.monto_objetivo,date:b.vence||b.fecha||b.fecha_objetivo,currency:currencyForPulso(b.moneda),recurrence:b.recurrencia,type:b.tipo,review:true});return;}
 if(action==='new-event'){openModal('event');return;}
 if(action==='new-obligation'){openModal('obligation');return;}
 if(action==='adopt-event'){const ev=list(state,'eventos').find(v=>v.id===id);if(ev)openModal('obligation',{eventId:ev.id,title:ev.titulo,amount:ev.monto,date:ev.fecha,currency:ev.moneda});return;}
 if(action==='capture-to-event'){const r=state.captureResult;if(state.recordedCaptures.includes(r?.id)){toast('Este resultado ya se incorpor\u00f3. Revisa tus acontecimientos.');return;}openModal('event',{title:r?.titulo||r?.establecimiento||'',amount:r?.monto||r?.total||'',date:r?.fecha,type:r?.productos?'gasto':'factura',review:true,sourceId:r?.id});return;}
 if(action==='agent-tab'){dirtyForm=false;state.agentTab=id;render();await load();return;}
 if(action==='activity-filter'){state.activityFilter=id;render();return;}
 if(action==='movement'){const m=state.data.movimientos?.movimientos?.find(m=>m.id===id);if(m)openModal('movement',{movement:m});return;}
 if(action==='reset-demo'){openModal('reset');return;}
 await perform(async()=>{
  if(action==='review-uncertainty'){await load(['movimientos','operaciones','grupos','metas','facturas']);openModal('uncertainty',{path:api.pendingWrite?.path||''});return;}
  if(action==='operation'){await openOperation(id);return;}
  if(action==='sync-operation'){await syncOperation(id);toast('Estado actualizado desde el origen de datos.');return;}
  if(action==='reject-operation'){const op=ensureOperation(await api.request(`/operaciones/${encodeURIComponent(id)}/rechazar`,{method:'POST',body:{},idempotencyKey:uid('reject')}));await load();openModal('operation',{},op);toast('Propuesta rechazada. No se movieron fondos.');return;}
  if(action==='bank-reject'){const op=state.modal?.op;if(!op?.belo?.transaction_id)throw new Error('Falta el identificador de confirmaci\u00f3n.');await api.request(`/simulado/transacciones/${encodeURIComponent(op.belo.transaction_id)}/rechazar`,{method:'POST',body:{},idempotencyKey:uid('reject-bank')});await syncOperation(id);return;}
  if(action==='discard-recommendation'){await api.request(`/agente/recomendaciones/${encodeURIComponent(id)}/descartar`,{method:'POST',body:{motivo:'Descartada por la persona desde el frontend'}});state.modal=null;await load();toast('Recomendacion descartada.');return;}
  if(action==='toggle-agent'){const active=state.data.agente?.activo;await api.request(active?'/agente/pausar':'/agente/activar',{method:'POST',body:{}});await load(['agente','permisos']);toast(active?(state.mode==='api'?'Agente pausado. Las operaciones manuales conservan sus controles y las propuestas existentes deben revisarse.':'Agente pausado. No se autorizar\u00e1n nuevas propuestas.'):'Agente activo para analizar y proponer. Seguir\u00e1 pidiendo tu permiso.');return;}
  if(action==='evaluate'){const r=await api.request('/agente/evaluar',{method:'POST',body:{}});await load();toast(r.resumen||'Evaluaci\u00f3n recibida del backend.');return;}
  if(action==='chat-suggestion'){state.agentTab='chat';await chatMessage(el.dataset.text);return;}
  if(action==='optimize-group'){const r=await api.request(`/grupos/${encodeURIComponent(id)}/optimizar`,{method:'POST',body:{}});if(r.mi_aporte_sugerido==null)throw new Error('El plan no contiene un aporte para la cuenta conectada.');if(Number(r.mi_aporte_sugerido)<=0){toast(r.sugerencia||'No hay un aporte viable bajo las restricciones actuales.',true);return;}openModal('contribute',{id,amount:r.mi_aporte_sugerido});if(r.viable===false)toast(r.sugerencia||'El plan grupal requiere ajustar su meta.',true);return;}
  if(action==='accept-invite'){await api.request(`/grupos/${encodeURIComponent(id)}/aceptar`,{method:'POST',body:{}});await load();toast('Invitaci\u00f3n aceptada. Ya puedes ver la meta compartida.');return;}
  if(action==='nat-sembrar'){await api.request('/natilleras/demo/sembrar',{method:'POST',body:{}});await load();toast('Parche de demostraci\u00f3n listo: 6 miembros y 10 meses de historia.');return;}
  if(action==='nat-ciclo'){const r=await api.request(`/natilleras/${encodeURIComponent(state.data.natilleras?.[0]?.id)}/ciclo`,{method:'POST',body:{}});await load();toast(r.se_envia?`Resumen listo: ${r.tarjetas.length} cosas.`:'Todo en orden: hoy no hay resumen.');return;}
  if(action==='nat-feedback'){const [tipo,reaccion]=String(id).split('|');await api.request(`/natilleras/${encodeURIComponent(state.data.natilleras?.[0]?.id)}/tarjetas/feedback`,{method:'POST',body:{tipo,reaccion}});toast('Anotado: lo tendr\u00e9 en cuenta ma\u00f1ana.');return;}
  if(action==='nat-multa'){const [mid,ok]=String(id).split('|');await api.request(`/natilleras/${encodeURIComponent(state.data.natilleras?.[0]?.id)}/multas/${encodeURIComponent(mid)}`,{method:'POST',body:{aprobar:ok==='1'}});await load();toast(ok==='1'?'Multa aplicada y registrada en el libro.':'Multa descartada.');return;}
  if(action==='nat-desembolsar'){const r=await api.request(`/natilleras/${encodeURIComponent(state.data.natilleras?.[0]?.id)}/prestamos/${encodeURIComponent(id)}/desembolsar`,{method:'POST',body:{via:'belo'}});if(r.operacion){await afterProposal(r.operacion);}else{await load();}return;}
  if(action==='analisis-correr'){toast('Analizando tu plan con IA: tarda alrededor de un minuto.');const r=await api.request('/agente/analisis',{method:'POST',body:{}});await load();openModal('analisis');toast(r.verificado?'An\u00e1lisis listo: cifras verificadas contra tus datos.':'An\u00e1lisis listo, con cifras por revisar.',!r.verificado);return;}
  if(action==='stack-check'){const r=await api.request('/stack/lector/revisar',{method:'POST',body:{}});await load();toast(r.error?`El lector no pudo revisar: ${r.error}`:r.nuevos?`Le\u00eddos ${r.procesados} de ${r.nuevos} correos nuevos.`:'Revis\u00e9 tu correo: no hay recibos nuevos.',!!r.error);return;}
  if(action==='stack-decision'){const [sid,decision]=String(id).split('|');const sub=await api.request(`/stack/suscripciones/${encodeURIComponent(sid)}/decision`,{method:'POST',body:{decision}});await load();if(state.modal?.kind==='stack-subscription'){const d=await api.request(`/stack/suscripciones/${encodeURIComponent(sid)}`);state.modal.payload={...state.modal.payload,data:d};drawModal(true);}toast({dejar_vencer:'Anotado: lo dejas vencer. Sale de tu plan y de tu costo mensual.',recuperar:'Anotado: lo recuperas. Qued\u00f3 como pendiente en tu plan.',cancelada:'Anotado como cancelado. Sale de tu plan.',mantener:'Vuelve a contar en tu plan.'}[decision]||`Estado: ${sub.estado}`);return;}
  if(action==='refresh'){dirtyForm=false;await load();toast(state.errors.salud?'Revisa el error de conexi\u00f3n.':'Datos actualizados.',!!state.errors.salud);return;}
  if(action==='oauth-connect'){if(location.protocol==='file:')throw new Error('Abre el frontend con npm run dev antes de conectar OAuth.');const r=await api.request(`/auth/conectar?formato=json&volver=${encodeURIComponent(location.origin+location.pathname)}`);const url=safeUrl(r.url,true);if(!url)throw new Error('La URL de autorizaci\u00f3n no es v\u00e1lida.');window.open(url,'_blank','noopener,noreferrer');toast('Completa la autorizaci\u00f3n en la p\u00e1gina de Belo y luego actualiza el estado.');return;}
  if(action==='confirm-reset'){if(state.mode!=='demo')throw new Error('El reinicio solo est\u00e1 disponible en la demo local.');api.demo.reset();state.data={};state.errors={};state.modal=null;state.chat=[];state.captureResult=null;state.scenario=null;state.recordedCaptures=[];state.uncertainty='';navigate('inicio');await load();toast('Demo reiniciada para los cuatro integrantes.');return;}
  if(action.startsWith('demo-')){if(state.mode!=='demo')throw new Error('Escenario exclusivo de la demo local.');const type=action==='demo-income'?'ingreso':action==='demo-risk'?'sospechoso':'factura';const r=await api.request('/demo/escenario',{method:'POST',body:{tipo:type}});if(type==='sospechoso'){state.agentTab='pendientes';navigate('agente');}else if(type==='factura')navigate('economia');await load();if(type==='sospechoso')openModal('operation',{},ensureOperation(r));toast(type==='ingreso'?'Ingreso demo recibido. No se ha autorizado ning\u00fan ahorro autom\u00e1tico.':type==='factura'?'Acontecimiento creado. Rev\u00edsalo antes de incluirlo en tu plan.':'Alerta demo creada. Necesita una revisi\u00f3n adicional.');}
 });
}
async function handleSubmit(form){const type=form.dataset.form,values=Object.fromEntries(new FormData(form));const key=state.modal?.requestKey||uid('request');
 await perform(async()=>{
  if(type==='acknowledge-uncertainty'){api.acknowledgeUncertainWrite(!!values.consent);state.uncertainty='';state.modal=null;render();toast('Nuevas solicitudes habilitadas. No se reenvio la solicitud anterior.');return;}
  if(type==='transfer'){const cur=values.moneda;const body={tipo:'transferencia',destino:values.destino.trim().replace(/^\$/,''),tipo_destino:'BELOTAG',moneda:cur,monto:amount(values.monto,cur),motivo:values.motivo.trim(),agente:'usuario'};await afterProposal(await api.request('/operaciones',{method:'POST',body,idempotencyKey:key}));return;}
  if(type==='exchange'){if(values.origen===values.destino)throw new Error('Elige dos monedas diferentes.');const buy=values.origen==='COLt';const body={tipo:'conversion',par:buy?`${values.destino}/${values.origen}`:`${values.origen}/${values.destino}`,lado:buy?'BUY':'SELL',moneda_monto:values.origen,monto:amount(values.monto,values.origen),motivo:values.motivo.trim(),agente:'usuario'};await afterProposal(await api.request('/operaciones',{method:'POST',body,idempotencyKey:key}));return;}
  if(type==='deposit'){await api.request('/simulado/deposito',{method:'POST',body:{moneda:values.moneda,monto:amount(values.monto,values.moneda),de:values.de},idempotencyKey:key});state.modal=null;await load();toast('Ingreso simulado registrado. No se ha movido dinero real.');return;}
  if(type==='new-group'||type==='new-goal'){const path=type==='new-group'?'/grupos':'/economia/metas',cur=values.moneda||'COLt';await api.request(path,{method:'POST',body:{nombre:values.nombre.trim(),descripcion:values.descripcion||'',meta:amount(values.meta,cur),moneda:cur,fecha:values.fecha,custodio_belotag:values.custodio_belotag?.trim().replace(/^\$/,''),icono:type==='new-group'?'users':'target'},idempotencyKey:key});if(state.modal?.payload.sourceId)state.recordedCaptures.push(state.modal.payload.sourceId);state.modal=null;navigate('grupos');await load(['grupos','metas']);toast(type==='new-group'?'Grupo creado. Puedes generar invitaciones.':'Meta creada en el plan.');return;}
  if(type==='contribute'||type==='contribute-personal'){
   const group=type==='contribute',id=form.dataset.id;
   if(state.mode==='api'){
    const g=(group?list(state,'grupos'):list(state,'metas')).find(x=>x.id===id);if(!g)throw new Error('Actualiza la meta antes de aportar.');
    const value=amount(values.monto,g.moneda);if(group)toUnits(value,'COLt');
    openModal('confirm-saving',{target:group?'group':'personal',id,nombre:g.nombre,monto:value,moneda:g.moneda,motivo:values.motivo,custodio:g.custodio_soy_yo,custodio_belotag:g.custodio_belotag,base_ahorrado:g.ahorrado});return;
   }
   const path=group?`/grupos/${encodeURIComponent(id)}/aportes`:`/economia/metas/${encodeURIComponent(id)}/aportes`;await afterProposal(await api.request(path,{method:'POST',body:{monto:amount(values.monto),moneda:'COLt',motivo:values.motivo},idempotencyKey:key}));return;
  }
  if(type==='confirm-saving'){const r=await confirmBookEntry(api,state.modal.payload,!!values.consent,key);if(r.operacion){await afterProposal(r);return;}state.modal=null;await load(['grupos','metas','economia']);toast(r.mensaje||'Apartado registrado. No hubo transferencia bancaria.');return;}
  if(type==='invite'){
   const body=state.mode==='api'?{nombre:values.nombre.trim(),belotag:values.destino.trim().replace(/^\$/,''),...(values.correo?{correo:values.correo.trim()}:{})}:{destino:values.destino.trim()};
   const r=await api.request(`/grupos/${encodeURIComponent(form.dataset.id)}/invitar`,{method:'POST',body,idempotencyKey:key});
   if(state.mode==='api'){if(!r.token)throw new Error('La API no devolvio el token de invitacion.');await load();openModal('invitation-created',{id:form.dataset.id,token:r.token});toast('Invitacion creada. Comparte su enlace.');}else{state.modal=null;await load();toast('Invitacion enviada. Falta su aceptacion.');}return;
  }
  if(type==='accept-token'){if(!values.consent)throw new Error('Debes confirmar la aceptacion.');await api.request(`/grupos/${encodeURIComponent(form.dataset.id)}/aceptar`,{method:'POST',body:{token:values.token.trim()},idempotencyKey:key});state.modal=null;state.inviteToken=null;await load(['grupos']);toast('Invitado registrado como integrante activo. No se conecto otra cuenta bancaria.');return;}
  if(type==='accept-recommendation'){
   const r=await acceptReviewedRecommendation(api,state.modal.payload.recommendation,!!values.consent,key);
   if(r.operacion){await afterProposal(r);return;}state.modal=null;await load(['recomendaciones','metas','economia']);toast(r.meta?'Ahorro contable registrado. No se movieron fondos.':'Cambio aceptado y consultado de nuevo.');return;
  }
  if(type==='approve'){
    const seen=state.modal?.op;if(!seen||seen.id!==form.dataset.id)throw new Error('La propuesta cambi\u00f3. Vuelve a abrirla.');if(!values.consent)throw new Error('Necesitamos tu autorizaci\u00f3n expl\u00edcita.');
    const fresh=hydrateOperation(await api.request(`/operaciones/${encodeURIComponent(seen.id)}`));
    if(fresh.estado!=='esperando_tu_ok'||quoteFingerprint(fresh)!==state.modal.fingerprint){replaceOperation(fresh);openModal('operation',{},fresh);toast('La propuesta cambi\u00f3. Revisa los nuevos datos y vuelve a confirmar.',true);return;}
    if(fresh.cotizacion?.vence&&new Date(fresh.cotizacion.vence).getTime()<Date.now()){openModal('operation',{},fresh);throw new Error('La cotizaci\u00f3n venci\u00f3. Rechaza esta propuesta y solicita una nueva.');}
    const risky=fresh.riesgo?.nivel==='alto';if(risky&&(!values.review||values.verification!=='CONFIRMO'))throw new Error('Completa primero la revisi\u00f3n de seguridad.');
    const r=ensureOperation(await api.request(`/operaciones/${encodeURIComponent(fresh.id)}/aprobar`,{method:'POST',body:{confirmacion:true,revision_riesgo:risky,cotizacion_vista:quoteFingerprint(fresh)},idempotencyKey:key}));
    await load();openModal('operation',{},r);toast(r.estado==='esperando_tu_ok'?'La API renov\u00f3 la cotizaci\u00f3n. Debes revisarla y autorizar otra vez.':r.estado==='bloqueada'?'La operaci\u00f3n fue bloqueada por las reglas vigentes.':'Permiso registrado. Falta confirmar el resultado.');return;
  }
  if(type==='bank-confirm'){if(!values.consent)throw new Error('Confirma la firma de demostracion.');const op=state.modal?.op;if(!op?.belo?.transaction_id)throw new Error('No hay una transaccion de Belo pendiente.');await api.request(`/simulado/transacciones/${encodeURIComponent(op.belo.transaction_id)}/aprobar`,{method:'POST',body:{},idempotencyKey:key});let latest;for(let i=0;i<8;i++){latest=await syncOperation(op.id);if(!['esperando_belo','en_proceso'].includes(latest.estado))break;await new Promise(resolve=>setTimeout(resolve,400));}toast(latest.estado==='completada'?'Confirmacion recibida. Los datos fueron actualizados.':'El backend todavia esta procesando. No repitas la operacion.');return;}
  if(type==='permissions-api'){
   const topes={};for(const [name,v] of Object.entries(values)){if(name.startsWith('topes_')&&v.trim()){const c=name.slice(6);toUnits(v,c);topes[c]=v;}}
   const split=v=>String(v||'').split(',').map(x=>x.trim()).filter(Boolean);
   await api.request('/agente/permisos',{method:'PUT',body:{nivel_autonomia:values.nivel_autonomia,topes_por_operacion:topes,tipos_permitidos:['conversion','transferencia'].filter(k=>values[k]),destinos_permitidos:split(values.destinos_permitidos),monedas_protegidas:split(values.monedas_protegidas)},idempotencyKey:key});await load(['permisos','agente']);toast('Permisos del servidor guardados. Se conserva la aprobacion humana.');return;
  }
  if(type==='reserve-api'){toUnits(values.monto,values.moneda);const current=await api.request('/cuenta/perfil');await api.request('/perfil',{method:'PUT',body:{nombre:current.nombre,belotag:current.belotag,moneda_base:current.moneda_base,pais:current.pais,colchon_minimo:{monto:values.monto,moneda:values.moneda}},idempotencyKey:key});await load(['economia']);toast('Colchon del plan guardado. No se bloqueo dinero en Belo.');return;}
  if(type==='permissions'){const p=state.data.permisos;for(const k of ['reserva_minima','limite_operacion','limite_diario'])toUnits(values[k]);if(toUnits(values.limite_diario)<toUnits(values.limite_operacion))throw new Error('El l\u00edmite diario no debe ser menor que el l\u00edmite por operaci\u00f3n.');await api.request('/agente/permisos',{method:'PUT',body:{...p,reserva_minima:values.reserva_minima,limite_operacion:values.limite_operacion,limite_diario:values.limite_diario,permitir_ahorro:!!values.permitir_ahorro,permitir_conversion:!!values.permitir_conversion,permitir_transferencia:!!values.permitir_transferencia,pedir_siempre:true,revisar_sospechosos:true,destinos_permitidos:values.destinos_permitidos.split(',').map(x=>x.trim()).filter(Boolean)},idempotencyKey:key});await load();toast('Permisos guardados. La aprobaci\u00f3n humana sigue siendo obligatoria.');return;}
  if(type==='chat'){await chatMessage(values.mensaje.trim());return;}
  if(type==='scenario'){const currency=state.data.economia?.moneda_base||'COLt';state.scenarioAmount=amount(values.compra,currency);state.scenario=await api.request('/economia/escenarios',{method:'POST',body:{compra:state.scenarioAmount,moneda:currency},idempotencyKey:key});render();toast('Escenario calculado. No se modificaron saldos ni metas.');return;}
  if(type==='event'||type==='obligation'||type==='income'){
   const isOb=type==='obligation',isIncome=type==='income',payload=state.modal?.payload||{},sourceId=payload.sourceId;
   if(payload.review&&!values.review)throw new Error('Revisa y confirma los datos interpretados.');
   const body={...values,monto:amount(values.monto,values.moneda||'COLt'),fecha:values.fecha,moneda:values.moneda||'COLt'};
   if(isOb&&state.mode==='api'&&form.dataset.eventId){const linked=linkEventsToObligations([{id:form.dataset.eventId}],await api.request('/economia/obligaciones'))[0];if(linked.estado==='incorporado')throw new Error('Este acontecimiento ya tiene una obligacion. Actualiza el plan.');}
   if(isOb){body.prioridad='alta';if(form.dataset.eventId)body.evento_id=form.dataset.eventId;if(sourceId)body.notas='Origen revisado: '+sourceId;}
   else if(sourceId)body.origen_captura_id=sourceId;
   await api.request(isOb?'/economia/obligaciones':isIncome?'/economia/ingresos-esperados':'/economia/eventos',{method:'POST',body,idempotencyKey:sourceId?`capture-${sourceId}`:form.dataset.eventId?`event-${form.dataset.eventId}`:key});
   if(sourceId)state.recordedCaptures.push(sourceId);state.modal=null;await load(['eventos','obligaciones','ingresos','economia','proyeccion']);toast(isOb?'Compromiso incorporado. No se ha pagado.':isIncome?'Ingreso esperado registrado, no sumado al saldo.':'Acontecimiento guardado. No autoriza movimientos.');return;
  }
  if(type==='capture-text'){state.captureResult=await api.request('/captura/texto',{method:'POST',body:{texto:values.texto},idempotencyKey:key});render();toast('Revisa y completa los datos antes de guardarlos.');return;}
  if(type==='receipt'){
   if(!state.selectedFile)throw new Error('Selecciona una foto o un PDF antes de analizar.');
   if(state.mode==='api'&&!values.consent)throw new Error('Autoriza el envio y almacenamiento del comprobante.');
   const fd=new FormData();fd.append('archivo',state.selectedFile);if(state.mode==='api')fd.append('crear_obligacion','false');
   state.captureResult=await api.request('/captura/factura',{method:'POST',body:fd,idempotencyKey:key});await load(['facturas','eventos']);toast(state.mode==='demo'?'Extraccion sintetica mostrada. Tu archivo no se analizo.':'Comprobante guardado por la API. Revisa el resultado; no se pago ni se creo una obligacion.');return;
  }
  if(type==='manual-receipt'){if(!values.consent)throw new Error('Autoriza guardar el comprobante.');state.captureResult=await api.request('/captura/factura',{method:'POST',body:{datos:{emisor:values.emisor,fecha:values.fecha,moneda:values.moneda,total:amount(values.total,values.moneda),categoria:'otros',es_cuenta_por_pagar:false,items:[]},crear_obligacion:false},idempotencyKey:key});state.modal=null;await load(['facturas','eventos']);toast('Comprobante registrado con datos manuales, sin lectura con IA.');return;}
  if(type==='seed-api'){if(!values.consent)throw new Error('Confirma la carga de datos ficticios.');const r=await api.request('/simulado/sembrar',{method:'POST',body:{},idempotencyKey:key});state.modal=null;await load();toast(r.mensaje||'Solicitud de siembra procesada. Los datos existentes no se reiniciaron.');return;}
 },form);
}
document.addEventListener('click',event=>{const el=event.target.closest('[data-action]');if(el){event.preventDefault();void handleAction(el.dataset.action,el);}else if(event.target.classList.contains('modal-overlay'))closeModal();});
document.addEventListener('input',event=>{if(app.contains(event.target)&&event.target.closest('form'))dirtyForm=true;});
document.addEventListener('submit',event=>{const form=event.target.closest('form[data-form]');if(form){event.preventDefault();void handleSubmit(form);}});
function selectFile(file){if(!file)return;const supported=['image/jpeg','image/png','image/webp','application/pdf'];if(!supported.includes(file.type)&&!(/\.(jpe?g|png|webp|pdf)$/i.test(file.name)&&!file.type)){toast('Usa JPG, PNG, WEBP o PDF.',true);return;}if(file.size>10*1024*1024){toast('El archivo supera el l\u00edmite de 10 MB.',true);return;}state.selectedFile=file;state.captureResult=null;render();}
document.addEventListener('change',event=>{const el=event.target;if(el.matches('[data-control="nat-asignar"]')&&el.value){void perform(async()=>{await api.request(`/natilleras/${encodeURIComponent(state.data.natilleras?.[0]?.id)}/pagos/${encodeURIComponent(el.dataset.id)}/asignar`,{method:'POST',body:{miembro_id:el.value}});await load();toast('Registrado. Ya aprend\u00ed ese nombre: no te vuelvo a preguntar.');});return;}if(el.matches('[data-control="persona"]')){if(state.mode!=='demo'||state.busy)return;api.demo.setUser(el.value);notices.clear();noticeRoot.innerHTML='';state.data={};state.errors={};state.modal=null;state.chat=[];state.scenario=null;state.captureResult=null;state.selectedFile=null;state.agentTab='pendientes';state.loading=true;render();void load();}else if(el.id==='receipt-file')selectFile(el.files?.[0]);});
document.addEventListener('dragover',event=>{const zone=event.target.closest('#dropzone');if(zone){event.preventDefault();zone.classList.add('dragover');}});
document.addEventListener('dragleave',event=>event.target.closest('#dropzone')?.classList.remove('dragover'));
document.addEventListener('drop',event=>{const zone=event.target.closest('#dropzone');if(zone){event.preventDefault();zone.classList.remove('dragover');selectFile(event.dataTransfer?.files?.[0]);}});
document.addEventListener('keydown',event=>{if(!state.modal)return;if(event.key==='Escape'){event.preventDefault();closeModal();}if(event.key==='Tab'){const items=[...modalRoot.querySelectorAll('button:not(:disabled),a[href],input:not(:disabled),textarea:not(:disabled),select:not(:disabled),summary,[tabindex="0"]')].filter(n=>n.offsetParent!==null);const first=items[0],last=items.at(-1);if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus();}else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus();}}});
window.addEventListener('hashchange',()=>{dirtyForm=false;state.modal=null;routeFromHash();state.loading=false;render();drawNotifications();window.scrollTo(0,0);void load();});
window.addEventListener('storage',event=>{if(event.key==='belo-life-demo-v1'&&state.mode==='demo'&&!state.busy&&!state.modal){/* Each tab maintains its explicit persona. Refresh via a page reload to avoid changing identity silently. */toast('La demo cambi\u00f3 en otra pesta\u00f1a. Recarga para sincronizar su estado.');}});
// A slow periodic reconciliation covers an event feed that is temporarily unavailable.
setInterval(()=>{if(state.mode==='api'&&!state.errors.perfil&&!state.errors.salud)queueRefresh();},Math.max(60000,config.pollInterval||60000));
document.addEventListener('visibilitychange',()=>{if(document.hidden){feed?.stop();setLiveStatus('paused');}else{syncLive();queueRefresh();}});
window.addEventListener('pagehide',()=>feed?.stop());
window.addEventListener('pageshow',()=>syncLive());
window.addEventListener('focus',()=>{if(state.mode==='api')queueRefresh();});
iniciarPWA();void revisarVersion().then(c=>{if(c)render();});document.addEventListener('visibilitychange',()=>{if(!document.hidden)void revisarVersion().then(c=>{if(c)render();});});routeFromHash();syncConnectionMeta();render();void load();
