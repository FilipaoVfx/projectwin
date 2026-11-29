/** Pulso 0.2.0 view adapter. No synthetic data and no financial execution here.
 * raw(path, options) is the authenticated HTTP transport. DemoBank bypasses this module.
 */
import {addAmounts,uid} from './domain.js';

// Same ISO aliases as the supplied backend app/tasas.py; no FX conversion is performed.
export function currencyForPulso(code){const value=String(code||'').trim();return ({COP:'COLt',ARS:'ARGt',BRL:'BRAt',MXN:'MEXt',CLP:'CHLt',PEN:'PERt',BOB:'BOLt',USD:'USDT',USDT:'USDT',USDC:'USDC'})[value.toUpperCase()]||value;}
export function linkEventsToObligations(events,obligations){return events.map(ev=>{const o=obligations.find(o=>String(o.notas||'').split('\n').includes('BeloLife:event:'+ev.id));return o?{...ev,estado:'incorporado',obligacion_id:o.id}:ev;});}

const numeric = value => typeof value==='string' && /^-?\d+(\.\d+)?$/.test(value);
const requireObject = (data,path) => {
 if(!data||typeof data!=='object'||Array.isArray(data))throw new Error(`Respuesta incompatible de ${path}. Consulta docs/API_CONTRACT.md.`);
 return data;
};
export function groupView(group) {
 const g=requireObject(group,'/grupos'), members=g.miembros||[];
 const goalTotal=(g.metas||[]).reduce((sum,m)=>addAmounts(sum,m.monto_objetivo||'0',g.moneda),'0');
 return {...g,ahorrado:g.saldo,meta:goalTotal,fecha:g.metas?.[0]?.fecha_objetivo,
  custodia:'custodio',administrador:members.find(m=>m.rol==='administrador')?.id,icono:'users',
  aportes:(g.aportes||[]).map(a=>({...a,nombre:members.find(m=>m.id===a.miembro_id)?.nombre||'Integrante',moneda:g.moneda}))};
}
export function goalView(g) {return {...g,meta:g.monto_objetivo,fecha:g.fecha_objetivo,icono:'target'};}
export function eventView(ev) {
 return {...ev,titulo:ev.descripcion,fuente:ev.fuente||ev.origen||'Registro',
  tipo:ev.datos?.tipo_visual||ev.tipo,estado:ev.datos?.obligacion_id?'incorporado':ev.estado};
}
export function receiptView(f) {return {...f,establecimiento:f.emisor,productos:(f.items||[]).map(p=>({...p,nombre:p.descripcion})),guardado:true};}
export function captureView(r) {
 if(r.factura)return {...receiptView(r.factura),...r,guardado:true,id:r.factura.id};
 const facts=(r.interpretacion?.hechos||[]).map(h=>({...h,moneda_original:h.moneda,moneda:currencyForPulso(h.moneda)||null})),first=facts[0];
 return {...r,id:uid('interpretacion'),titulo:r.interpretacion?.resumen||'Interpretacion',hechos:facts,
  monto:first?.monto,fecha:first?.fecha,moneda:first?.moneda,guardado:!!r.aplicado};
}
export function permissionView(p) {
 return {...p,permitir_conversion:p.tipos_permitidos?.includes('conversion'),
  permitir_transferencia:p.tipos_permitidos?.includes('transferencia'),pedir_siempre:true,revisar_sospechosos:true};
}
export function scenarioView(r) {
 const before=r.antes?.libre_30_dias,after=r.despues?.libre_30_dias;
 if(!numeric(before)||!numeric(after))throw new Error('La simulacion no contiene disponibilidad verificable.');
 return {...r,libreAntes:before,libreDespues:after,
  viable:r.permitido_por_pacto===true&&Number(after)>=0&&(r.despues?.proyeccion?.dias_bajo_colchon||0)===0,
  deficit:Math.max(0,-Number(after)),explicacion:r.explicacion};
}
export class PulsoAdapter {
 constructor(raw){this.raw=raw;}
 async request(original,options={}){
  let path=original, method=(options.method||'GET').toUpperCase(), body=options.body;
  const pure=path.split('?')[0],get=method==='GET';
  if(pure==='/cuenta/perfil')path=path.replace('/cuenta/perfil','/perfil');
  if(/^\/economia\/metas\/[^/]+\/aportes$/.test(pure))throw new Error('Esta API registra ahorro mediante PUT de la meta, despues de una confirmacion explicita. No soporta esta ruta de aportes.');
  if(pure==='/grupos/invitaciones')throw new Error('Esta API no tiene una bandeja de invitaciones por cuenta. Usa el token del grupo.');
  if(pure==='/agente/permisos'&&method==='PUT'){
   if(body?.nivel_autonomia==='autonomo')throw new Error('Esta interfaz requiere permiso humano: el nivel autonomo no esta habilitado.');
   body=Object.fromEntries(['nivel_autonomia','tope_autonomo','topes_por_operacion','monedas_protegidas','destinos_permitidos','tipos_permitidos'].filter(k=>body?.[k]!==undefined).map(k=>[k,body[k]]));
  }
  if(pure==='/agente/activar'&&method==='POST'){
   if(body?.nivel_autonomia==='autonomo')throw new Error('Activa el agente en modo proponer para conservar el permiso humano.');
   body={...body,nivel_autonomia:body?.nivel_autonomia||'proponer'};
  }
  if(pure==='/agente/evaluar'&&method==='POST'){
   const status=await this.raw('/agente/estado');
   if(status.nivel_autonomia==='autonomo')throw new Error('El servidor esta en modo autonomo. Cambia a Proponer en Permisos antes de analizar.');
  }
  if(pure==='/grupos'&&method==='POST'){
   body={nombre:body.nombre,descripcion:body.descripcion||null,moneda:body.moneda||'COLt',
    ...(body.custodio_belotag?{custodio_belotag:body.custodio_belotag}:{}),
    ...(body.reglas?{reglas:body.reglas}:{}),
    meta:typeof body.meta==='object'?body.meta:{nombre:body.nombre,monto_objetivo:body.meta,fecha_objetivo:body.fecha}};
  }
  if(pure==='/economia/metas'&&method==='POST')body={nombre:body.nombre,monto_objetivo:body.monto_objetivo||body.meta,moneda:body.moneda||'COLt',fecha_objetivo:body.fecha_objetivo||body.fecha,prioridad:body.prioridad||'media'};
  if(pure==='/economia/obligaciones'&&method==='POST')body={nombre:body.nombre,monto:body.monto,moneda:body.moneda||'COLt',vence:body.vence||body.fecha,recurrencia:body.recurrencia||'unica',prioridad:body.prioridad||'media',...(body.destino?{destino:body.destino}:{}),...((body.notas||body.evento_id)?{notas:[body.notas,body.evento_id?'BeloLife:event:'+body.evento_id:null].filter(Boolean).join('\n')}:{})};
  if(pure==='/economia/eventos'&&method==='POST')body={descripcion:body.descripcion||body.titulo,tipo:['ingreso','gasto','cambio_precio','cambio_obligacion','alerta','nota','otro'].includes(body.tipo)?body.tipo:'nota',monto:body.monto,moneda:body.moneda||'COLt',fecha:body.fecha,datos:{...body.datos,tipo_visual:body.tipo}};
  if(pure==='/captura/texto'&&method==='POST')body={texto:body.texto,aplicar:false};
  if(pure==='/economia/escenarios'&&method==='POST'&&body?.compra!==undefined){
   path='/agente/simular';body={accion:{tipo:'gasto',nombre:'Compra o gasto hipotetico',monto:body.compra,moneda:body.moneda||'COLt'},dias:30};
  }
  if(get&&pure==='/economia/resumen'){
   const [r,d]=await Promise.all([this.raw(path,options),this.raw('/economia/disponibilidad?dias=30')]);
   if(!numeric(r.total)||!numeric(d.libre))throw new Error('El resumen no contiene montos verificables.');
   return {...r,saldo:r.total,libre:d.libre,reserva:d.comprometido?.colchon,obligaciones:d.comprometido?.obligaciones,metas:d.comprometido?.metas,ingresos_esperados:r.ingresos_esperados_30_dias?.total,detalle_disponibilidad:d};
  }
  if(get&&pure==='/economia/proyeccion'){
   const [base,conservative]=await Promise.all([this.raw('/economia/proyeccion?dias=30',options),this.raw('/economia/proyeccion?dias=30&conservador=true',options)]);
   const serie=base.serie||[],cons=new Map((conservative.serie||[]).map(x=>[x.fecha,x]));
   return {...base,conservadora:conservative,puntos:serie.filter((_,i)=>i%5===0||i===serie.length-1).map(x=>({fecha:x.fecha,saldo:cons.get(x.fecha)?.saldo,con_ingresos_esperados:x.saldo})),etiquetas:['Escenario conservador','Escenario base']};
  }
  if(get&&pure==='/consumo/cesta'){
   const [basket,prices]=await Promise.all([this.raw('/consumo/cesta?meses=6',options),this.raw('/consumo/precios?meses=6',options)]);
   if(!Array.isArray(basket.items)||!Array.isArray(prices.productos))throw new Error('La cesta o sus precios no tienen el formato esperado.');
   return basket.items.map(x=>{const p=prices.productos.find(p=>p.producto===x.producto);return {...x,...p,nombre:x.producto,p0:p?.primer_precio,pt:p?.ultimo_precio,q:null,unidad:'Precio unitario registrado'};});
  }
  const result=await this.raw(path,{...options,method,body});
  if(pure==='/agente/permisos')return permissionView(requireObject(result,path));
  if(pure==='/agente/auditoria'&&get)return result.map(x=>({...x,fecha:x.creado,operacion_id:x.referencia?.tipo==='operacion'?x.referencia.id:null}));
  if(pure==='/grupos'||/^\/grupos\/[^/]+$/.test(pure))return Array.isArray(result)?result.map(groupView):groupView(result);
  if(pure==='/economia/metas'||/^\/economia\/metas\/[^/]+$/.test(pure))return Array.isArray(result)?result.map(goalView):goalView(result);
  if(pure==='/economia/eventos')return Array.isArray(result)?result.map(eventView):eventView(result);
  if(pure==='/economia/obligaciones')return Array.isArray(result)?result.map(x=>({...x,fecha:x.vence})):({...result,fecha:result.vence});
  if(pure==='/economia/ingresos-esperados'&&get)return result.map(x=>({...x,nombre:x.descripcion}));
  if(pure==='/consumo/facturas'&&get)return result.map(receiptView);
  if(pure==='/consumo/inflacion'&&get)return {...result,change:result.variacion_pct,products:result.productos_considerados,periodo:typeof result.periodo==='object'?`${result.periodo.desde} a ${result.periodo.hasta}`:result.periodo,cobertura:result.cobertura_de_la_cesta==null?'Cobertura no informada.':`Cobertura observada: ${result.cobertura_de_la_cesta}% del gasto registrado. No es el IPC oficial.`,metodo:'Indice reportado por Pulso'};
  if(pure==='/captura/texto'&&method==='POST')return captureView(result);
  if(pure==='/captura/factura'&&method==='POST')return captureView(result);
  if(pure==='/economia/escenarios'&&path==='/agente/simular')return scenarioView(result);
  if(/^\/grupos\/[^/]+\/optimizar$/.test(pure))return {...result,mi_aporte_sugerido:result.plan?.find(x=>x.miembro_id==='yo')?.aporte_por_periodo};
  return result;
 }
}
