import {escapeHtml as e,money,labelCurrency} from './domain.js';
import {icon,button} from './components.js';
export function notificationItems(ops=[],recs=[]){
 const pending=ops.filter(o=>o.id!=null&&['esperando_tu_ok','esperando_belo'].includes(o.estado));
 const rows=pending.map(o=>{const risk=o.riesgo?.nivel==='alto',sale=o.cotizacion?.sale?.[0];return {key:`op:${o.id}:${o.estado}:${risk}`,id:String(o.id),action:'operation',risk,title:risk?'Movimiento requiere revisión adicional':o.estado==='esperando_belo'?'Confirmación pendiente':'Movimiento necesita tu autorización',detail:sale?.monto!=null?`${money(sale.monto,sale.moneda)} ${labelCurrency(sale.moneda||'')} · ${o.solicitud?.destino||o.cotizacion?.entra?.destino||'Revisa los detalles'}`:'Revisa los detalles antes de continuar.'};});
 for(const r of recs){if(r.id==null||!['pendiente','propuesta'].includes(r.estado)||r.operacion_id)continue;const risk=r.urgencia==='alta';rows.push({key:`rec:${r.id}`,id:String(r.id),action:'review-recommendation',risk,title:r.titulo||'Tu agente tiene una recomendación',detail:r.detalle||'Revisa la propuesta del agente.'});}
 return rows.sort((a,b)=>Number(b.risk)-Number(a.risk));
}
/** Solo saltan como aviso flotante las cosas que piden una acción tuya ahora: un movimiento que espera tu permiso o
 * tu firma, o una recomendación urgente. El resto vive en la campana. Lo que ya viste o cerraste no vuelve a saltar,
 * ni siquiera al recargar (se recuerda en este dispositivo). */
export function isFloating(n){return n.action==='operation'||n.risk;}
const VISTOS='belo-life-avisos-vistos-v1';
function leerVistos(){try{const v=JSON.parse(localStorage.getItem(VISTOS)||'[]');return new Set(Array.isArray(v)?v:[]);}catch{return new Set();}}
export class NotificationQueue{
 constructor({persist=true}={}){this.persist=persist;this.seen=persist?leerVistos():new Set();this.items=[];}
 save(){if(!this.persist)return;try{localStorage.setItem(VISTOS,JSON.stringify([...this.seen].slice(-300)));}catch{}}
 update(rows){const keys=new Set(rows.map(r=>r.key));this.items=this.items.filter(r=>keys.has(r.key));let nuevo=false;for(const r of rows){if(isFloating(r)&&!this.seen.has(r.key)){this.seen.add(r.key);this.items.push(r);nuevo=true;}}if(nuevo)this.save();this.items=this.items.map(r=>rows.find(x=>x.key===r.key)||r).sort((a,b)=>Number(b.risk)-Number(a.risk));return this.items;}
 dismiss(key){this.items=this.items.filter(r=>r.key!==key);this.seen.add(key);this.save();}
 clear(){this.items=[];}
}
export function renderNotification(n){return `<article class="live-notice ${n.risk?'risk':''}" role="${n.risk?'alert':'status'}"><div class="live-notice-head"><span class="tile-icon ${n.risk?'amber':'mint'}">${icon(n.risk?'shield':'bell',22)}</span><div class="grow"><small>${n.risk?'REVISIÓN PRIORITARIA':'BELO LIFE · NOTIFICACIÓN'}</small><strong>${e(n.title)}</strong></div>${button('dismiss-notification','',{id:n.key,ic:'close',cls:'icon-button',extra:'aria-label="Cerrar notificación"'})}</div><p>${e(n.detail)}</p><div class="live-notice-actions">${button('dismiss-notification','Ver después',{id:n.key,cls:'btn btn-outline btn-small'})}${button(n.action,'Revisar',{id:n.id,cls:'btn btn-primary btn-small'})}</div></article>`;}
