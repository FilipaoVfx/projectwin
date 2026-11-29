/** Versión de la app que está corriendo (la marca el build) y aviso cuando hay una más nueva publicada. */
import {escapeHtml as e} from './domain.js';
export const VERSION=globalThis.BELO_VERSION||{codigo:'dev',fecha:'sin compilar'};
let nueva=null;
export function versionTexto(){return `Versi\u00f3n ${VERSION.fecha} \u00b7 ${VERSION.codigo}`;}
export function versionNueva(){return nueva;}
/** Pregunta por la versión publicada (sin caché). Devuelve true si cambió el estado. */
export async function revisarVersion(){
 if(VERSION.codigo==='dev'||typeof fetch==='undefined')return false;
 try{const r=await fetch('/version.json',{cache:'no-store',credentials:'same-origin'});if(!r.ok)return false;const v=await r.json();
  const antes=nueva;nueva=v.codigo&&v.codigo!==VERSION.codigo?v:null;return (antes?.codigo||null)!==(nueva?.codigo||null);}catch{return false;}
}
export async function actualizar(){
 try{const reg=await navigator.serviceWorker?.getRegistration();await reg?.update();}catch{}
 location.reload();
}
export function versionChip(){
 const n=nueva;
 return `<span class="version-chip" title="${e(VERSION.creada||'')}">${e(versionTexto())}${n?` \u00b7 <button type="button" class="text-link version-nueva" data-action="app-update">Hay una nueva (${e(n.codigo)}): actualizar</button>`:' \u00b7 al d\u00eda'}</span>`;
}
