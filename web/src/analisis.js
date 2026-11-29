/** El Pulso de hoy y el análisis con IA (crítico → motor → explicador). Las cifras las calcula el motor; la IA las explica
 * y cada número se verifica contra los datos antes de mostrarse. */
import {escapeHtml as e} from './domain.js';
import {icon,button,badge,panelTitle} from './components.js';

export const ANALISIS_RESOURCES={pulsoHoy:'/agente/pulso',analisis:'/agente/analisis'};
const SEV={alta:'danger',media:'warning',baja:'neutral'};

export function pulsoCard(s){
 const p=s.data.pulsoHoy,a=s.data.analisis,hoy=new Date().toLocaleDateString('en-CA',{timeZone:'America/Bogota'});
 const delDia=a&&a.fecha===hoy?a:null,x=delDia?.explicacion;
 if(!p&&!x)return '';
 const tarjetas=(p?.tarjetas||[]).map(t=>`<li class="pulso-item"><span class="pulso-dot ${t.nivel===0?'alta':t.nivel===1?'media':'baja'}"></span><span>${e(t.titulo)}</span></li>`).join('');
 return `<section class="panel pulso-card top-gap">${panelTitle('Tu Pulso de hoy',x?badge(delDia.verificado?'Cifras verificadas':'Revisar cifras',delDia.verificado?'mint':'warning'):'','spark')}
 ${x?`<p class="pulso-titular">${e(x.titular)}</p><p class="pulso-resumen">${e(x.resumen)}</p><div class="pulso-acciones">${button('analisis-ver','Ver el análisis',{ic:'arrowRight',cls:'btn btn-small btn-primary'})}${button('analisis-correr','Analizar de nuevo',{ic:'refresh',cls:'btn btn-small btn-outline'})}</div>`
  :`<p class="muted">Tu agente puede revisar tu plan con IA: busca lo que las reglas no ven, simula escenarios y te lo explica con cifras verificadas.</p>${button('analisis-correr','Analizar con IA',{ic:'spark',cls:'btn btn-small btn-primary'})}`}
 ${p?(p.silencio&&!tarjetas?'<p class="muted top-gap">Hoy todo está en orden.</p>':`<ul class="pulso-lista">${tarjetas}</ul><p class="pulso-fin">${e(p.cierre||'Eso es todo por hoy.')}</p>`):''}</section>`;
}

export function analisisDialog(s,{frame}){
 if(s.modal?.kind!=='analisis')return null;
 const a=s.data.analisis,x=a?.explicacion;
 if(!x)return frame('Análisis','Todavía no hay un análisis.','<p class="muted">Usa «Analizar con IA» en Inicio.</p>','TU PULSO');
 const c=a.critica||{};
 const lista=(xs)=>xs?.length?`<ul class="analisis-lista">${xs.map(t=>`<li>${e(t)}</li>`).join('')}</ul>`:'<p class="muted">—</p>';
 const sims=(a.simulacion?.escenarios||[]).filter(z=>z.nombre!=='Actual (sin cambios)');
 return frame(x.titular,`${a.modelo} · ${a.segundos?.total||'?'} s · ${a.verificado?'cifras verificadas contra tus datos':'hay cifras sin verificar: '+(a.cifras_no_verificadas||[]).join(', ')}`,`
 <p class="analisis-resumen">${e(x.resumen)}</p>
 <section class="analisis-bloque analisis-reco"><h3>${icon('check',16)} Recomendación</h3><p><strong>${e(x.recomendacion.accion)}</strong></p><p>${e(x.recomendacion.por_que)}</p><p class="muted">${e(x.recomendacion.compromiso)}</p></section>
 ${x.plan_explicado?.length?`<section class="analisis-bloque"><h3>${icon('exchange',16)} Rutas de pago</h3>${x.plan_explicado.map(p=>`<article class="analisis-ruta"><strong>${e(p.pago)}</strong><p>${e(p.ruta)}</p><p class="muted">${e(p.por_que)}</p><p class="tiny">${icon('clock',13)} ${e(p.cuando)}</p></article>`).join('')}</section>`:''}
 ${x.escenarios?.length?`<section class="analisis-bloque"><h3>${icon('chart',16)} Escenarios que simuló el motor</h3>${x.escenarios.map(z=>`<article class="analisis-ruta"><strong>${e(z.nombre)}</strong><p>${e(z.resultado)}</p><p class="muted">${e(z.lectura)}</p></article>`).join('')}${sims.length?`<p class="tiny muted">${sims.length} escenario(s) calculados con tus datos; la IA no los inventa.</p>`:''}</section>`:''}
 ${x.riesgos?.length?`<section class="analisis-bloque"><h3>${icon('warning',16)} Riesgos</h3>${x.riesgos.map(r=>`<p class="analisis-riesgo">${badge(r.severidad,SEV[r.severidad]||'neutral')} ${e(r.texto)}</p>`).join('')}</section>`:''}
 <section class="analisis-bloque"><h3>${icon('help',16)} Qué cambiaría la decisión</h3>${lista(x.que_cambiaria_la_decision)}</section>
 ${x.datos_faltantes?.length?`<section class="analisis-bloque"><h3>${icon('file',16)} Datos que faltan</h3>${lista(x.datos_faltantes)}</section>`:''}
 ${c.diagnostico?`<details class="analisis-critico"><summary>Lo que vio el crítico</summary><p>${e(c.diagnostico)}</p>${(c.riesgos||[]).map(r=>`<p class="tiny">${badge(r.severidad,SEV[r.severidad]||'neutral')} ${e(r.titulo)} <span class="muted">· ${e((r.evidencia||[]).join(' · '))}</span></p>`).join('')}</details>`:''}
 <p class="tiny muted top-gap">La IA explica; las cifras y las rutas las calcula el motor, y nada se mueve sin tu OK y la firma en Belo.</p>
 <div class="dialog-actions">${button('close-modal','Cerrar',{cls:'btn btn-primary full'})}</div>`,'TU PULSO');
}
