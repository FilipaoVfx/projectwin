/** Natillera: la vista mínima del tesorero. El agente trabaja por correo; aquí se ve el resumen finito y se aprueba.
 * Nunca muestra razones privadas: la API solo entrega señales. */
import {escapeHtml as e,dayLabel} from './domain.js';
import {icon,button,badge,heading,panelTitle,note,statCard} from './components.js';

export const NATILLERA_RESOURCES={natilleras:'/natilleras'};
const pesos=(v,hidden)=>hidden?'$ ••••':'$'+Math.round(Number(v)||0).toLocaleString('es-CO');
const ICONOS={APROBACION:['shield','amber'],RIESGO:['warning','amber'],POR_IDENTIFICAR:['help','purple'],VOTACION:['users','purple'],HITO:['calendar','mint'],CAJA:['wallet','mint'],CONCILIADOS:['check','mint'],PROYECCION:['trend','mint']};

function tarjetaResumen(t){const [ic,tone]=ICONOS[t.tipo]||['bell','muted'];return `<article class="nat-card"><span class="tile-icon ${tone}">${icon(ic,18)}</span><p>${e(t.texto)}</p>${t.prioridad<=5?'':''}<div class="nat-card-fb">${['util','no_util','ocultar'].map(r=>button('nat-feedback',{util:'Útil',no_util:'No útil',ocultar:'No me muestres esto'}[r],{id:`${t.tipo}|${r}`,cls:'text-link tiny'})).join(' · ')}</div></article>`;}

export function natilleraPage(s){
 const n=(Array.isArray(s.data.natilleras)?s.data.natilleras:[])[0],r=s.data.natilleraResumen,sim=s.data.salud?.modo==='simulado';
 const head=heading('TU NATILLERA','La natillera, sin Excel ni cobros incómodos.','Pulso lee el correo de la natillera, concilia, recuerda en privado y te deja un resumen corto. Las razones de cada quien no salen de él.',
  n?button('nat-ciclo','Revisar ahora',{ic:'refresh',cls:'btn btn-outline'}):(sim?button('nat-sembrar','Crear la natillera de demostración',{ic:'plus',cls:'btn btn-primary'}):''));
 if(!n)return `${head}${note(s.errors.natilleras?s.errors.natilleras.message:'Todavía no hay una natillera. Se crea con su reglamento en lenguaje natural.','neutral','users')}`;
 const pend=n.por_identificar||[],multas=n.multas_propuestas||[],porDes=(n.prestamos||[]).filter(p=>p.estado==='por_desembolsar'),abiertas=(n.votaciones||[]).filter(v=>v.estado==='abierta');
 const nombre=id=>n.miembros.find(m=>m.id===id)?.nombre||id;
 const aprobar=[...porDes.map(p=>`<div class="nat-row"><div class="grow"><strong>Desembolsar ${pesos(p.propuesto,s.hidden)} a ${e(nombre(p.miembro_id))}</strong><small>Aprobado por votación · ${p.plazo_meses} cuotas de ${pesos(p.plan?.[0]?.cuota,s.hidden)}. Lo firmas en tu app de Belo.</small></div>${button('nat-desembolsar','Preparar',{id:p.id,cls:'btn btn-small btn-primary'})}</div>`),
  ...multas.map(x=>`<div class="nat-row"><div class="grow"><strong>Multa de ${pesos(x.monto,s.hidden)} a ${e(nombre(x.miembro_id))}</strong><small>${x.dias_tarde} días de atraso (cuota del ${e(x.limite)}). Igual para todos.</small></div>${button('nat-multa','Aplicar',{id:`${x.id}|1`,cls:'btn btn-small btn-outline'})}${button('nat-multa','No',{id:`${x.id}|0`,cls:'text-link tiny'})}</div>`),
  ...pend.map(p=>`<div class="nat-row"><div class="grow"><strong>${pesos(p.monto,s.hidden)} de «${e(p.nombre)}»</strong><small>No sé de quién es. Dime una vez y lo aprendo.</small></div><select class="nat-asignar" data-control="nat-asignar" data-id="${e(p.id)}" aria-label="Asignar pago"><option value="">¿De quién?</option>${n.miembros.filter(m=>!m.tesorero).map(m=>`<option value="${e(m.id)}">${e(m.nombre)}</option>`).join('')}</select></div>`)].join('');
 return `${head}
 <div class="stats-grid top-gap">${statCard('Caja',pesos(n.caja,s.hidden),{ic:'wallet',caption:`Disponible para prestar: ${pesos(n.disponible_para_prestar,s.hidden)}`,tone:'highlight'})}${statCard('Próxima cuota',n.proxima_fecha_limite?dayLabel(n.proxima_fecha_limite):'—',{ic:'calendar',caption:`${pesos(n.reglamento.reglas.cuota.monto,s.hidden)} ${n.reglamento.reglas.cuota.periodicidad}`})}${statCard('Miembros',String(n.miembros.length),{ic:'users',caption:`${n.miembros.filter(m=>m.cuotas_pendientes).length} con cuotas pendientes`})}</div>
 <div class="economy-grid top-gap"><section>
 <section class="panel">${panelTitle('El resumen de hoy',r?badge(r.se_envia?`${r.tarjetas.length} cosas`:'Todo en orden',r.se_envia?'mint':'neutral'):'')}${r?(r.se_envia?`<div class="nat-cards">${r.tarjetas.map(tarjetaResumen).join('')}</div><p class="nat-fin">Eso es todo por hoy.</p>`:'<p class="muted">Hoy no hay nada que valga la pena: el silencio también es una función.</p>'):'<p class="muted">El ciclo nocturno corre a las 2:00 y el resumen llega a las 7:00.</p>'}${r?.acciones_automaticas?.length?`<p class="tiny muted top-gap">Hice solo, en privado: ${e(r.acciones_automaticas.join(' · '))}.</p>`:''}</section>
 ${aprobar?`<section class="panel top-gap">${panelTitle('Para aprobar',badge(String(porDes.length+multas.length+pend.length),'warning'))}${aprobar}</section>`:''}
 <section class="panel top-gap">${panelTitle('Miembros')}${n.miembros.map(m=>`<div class="nat-row"><div class="grow"><strong>${e(m.nombre)}${m.tesorero?' · tesorería':''}</strong><small>Ahorró ${pesos(m.ahorro,s.hidden)}${m.memoria?.a_tiempo_pct!=null?` · ${m.memoria.a_tiempo_pct} % a tiempo`:''}${m.deuda_prestamos?` · debe ${pesos(m.deuda_prestamos,s.hidden)} de préstamo`:''}</small></div>${m.cuotas_pendientes?badge(`${m.cuotas_pendientes} pendiente${m.cuotas_pendientes>1?'s':''}`,'warning'):badge('Al día','mint')}</div>`).join('')}</section></section>
 <aside>
 ${abiertas.length?`<section class="panel">${panelTitle('Votaciones')}${abiertas.map(v=>`<div class="nat-row"><div class="grow"><strong>${e(v.tema)}</strong><small>${v.votos_si} sí · ${v.votos_no} no · cierra el ${e(v.cierre)}. Se vota respondiendo SÍ o NO al correo; el motivo es privado.</small></div></div>`).join('')}</section>`:''}
 <section class="panel ${abiertas.length?'top-gap':''}">${panelTitle('Señales',null,'bell')}${(n.senales||[]).slice(0,8).map(x=>`<div class="nat-row"><div class="grow"><small>${e(x.texto)}</small></div></div>`).join('')||'<p class="muted">Sin novedades.</p>'}<p class="tiny muted top-gap">Ves lo que cada quien propone, no por qué: las razones personales quedan solo con el agente.</p></section>
 ${note(`Reglamento versión ${n.reglamento.version}. Préstamos al ${(Number(n.reglamento.reglas.prestamos.tasa_mensual)*100).toFixed(1)} % mensual (usura vigente ${(Number(n.usura.ea)*100).toFixed(2)} % E.A., ${e(n.usura.vigencia)}). La natillera no lee Belo: solo te pide aprobaciones, que llegan a tu app de Belo.`,'mint','shield')}
 </aside></div>`;
}
