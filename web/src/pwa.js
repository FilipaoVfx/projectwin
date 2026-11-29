/** PWA: registro del service worker e instalación. Sin dependencias. */
import {escapeHtml as e} from './domain.js';
import {icon,button} from './components.js';
let aviso=null;
export function iniciarPWA(){
 if(typeof window==='undefined')return;
 window.addEventListener('beforeinstallprompt',ev=>{ev.preventDefault();aviso=ev;});
 window.addEventListener('appinstalled',()=>{aviso=null;});
 const seguro=location.protocol==='https:'||['localhost','127.0.0.1'].includes(location.hostname);
 if('serviceWorker' in navigator&&seguro)window.addEventListener('load',()=>{navigator.serviceWorker.register('/sw.js').catch(()=>{});});
}
export function instalada(){return typeof window!=='undefined'&&(window.matchMedia?.('(display-mode: standalone)').matches||navigator.standalone===true);}
/** Devuelve true si el navegador mostró su propio diálogo de instalación. */
export async function instalar(){if(!aviso)return false;const ev=aviso;aviso=null;await ev.prompt();return true;}
export function installDialog(s,{frame}){
 if(s.modal?.kind!=='install-help')return null;
 const ios=/iphone|ipad|ipod/i.test(navigator.userAgent||'');
 const pasos=ios?[['send','Toca Compartir en Safari.'],['plus','Elige «Agregar a pantalla de inicio».'],['check','Abre Belo Life desde su \u00edcono.']]:[['dots','Abre el men\u00fa del navegador (\u22ee).'],['download','Elige «Instalar app» o «Agregar a pantalla principal».'],['check','Abre Belo Life desde su \u00edcono.']];
 return frame('Instala Belo Life','Como una app m\u00e1s de tu celular, a pantalla completa.',`<ol class="install-steps">${pasos.map(([ic,t])=>`<li><span class="tile-icon mint">${icon(ic,18)}</span>${e(t)}</li>`).join('')}</ol><p class="tiny muted">Tus saldos y propuestas siempre vienen del servidor: la app instalada no guarda datos financieros.</p><div class="dialog-actions">${button('close-modal','Entendido',{cls:'btn btn-primary full'})}</div>`,'APP');
}
