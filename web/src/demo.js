import {toUnits,fromUnits,addAmounts,subtractAmounts,evaluateOperation,calculateBasket,simulatePlan,uid,clone,PRECISION} from './domain.js';

const KEY='belo-life-demo-v1';
const now=()=>new Date().toISOString();
const dateIn=days=>new Date(Date.now()+days*86400000).toISOString();
const fail=(message,status=400)=>{const e=new Error(message);e.status=status;throw e;};
const policies=()=>({pausado:false,permitir_ahorro:true,permitir_conversion:true,permitir_transferencia:true,pedir_siempre:true,revisar_sospechosos:true,reserva_minima:'2000000',limite_operacion:'500000',limite_diario:'800000',topes_por_moneda:{USDT:'100',USDC:'100',BRAt:'500'},destinos_permitidos:['ana.demo','daniel.demo','sofia.demo','laura.demo','grupo:g1','grupo:g2']});
function seed() {
  const profiles=[['laura','Laura','laura.demo','6250000'],['ana','Ana','ana.demo','4800000'],['daniel','Daniel','daniel.demo','5400000'],['sofia','Sof\u00eda','sofia.demo','3500000']];
  const users=Object.fromEntries(profiles.map(([id,nombre,belotag,amount])=>[id,{
    perfil:{id,nombre,belotag,iniciales:nombre.slice(0,1),email:`${id}@ejemplo.test`},
    saldos:[{moneda:'COLt',nombre:'Pesos colombianos',disponible:amount,rendimiento_anual:'0.10'},{moneda:'USDT',nombre:'Tether USD',disponible:'380.500000',rendimiento_anual:'0.05'},{moneda:'USDC',nombre:'USD Coin',disponible:'125.000000',rendimiento_anual:'0.04'},{moneda:'BRAt',nombre:'Reales brasile\u00f1os',disponible:'0.00',rendimiento_anual:'0'}],
    permisos:{...policies(),reserva_minima:id==='laura'?'2000000':'1000000'},
    metas:[{id:`meta-${id}`,nombre:'Mi pr\u00f3ximo computador',meta:'3000000',ahorrado:'650000',moneda:'COLt',fecha:dateIn(90),icono:'laptop'}],
    obligaciones:[{id:`o1-${id}`,nombre:'Arriendo',monto:'1200000',fecha:dateIn(3),estado:'pendiente',prioridad:'alta'},{id:`o2-${id}`,nombre:'Alimentaci\u00f3n y servicios',monto:'600000',fecha:dateIn(10),estado:'pendiente',prioridad:'alta'}],
    ingresos:[{id:`i1-${id}`,nombre:'Proyecto freelance',monto:'2500000',fecha:dateIn(14),estado:'esperado',confirmado:false}],
    eventos:[{id:`e1-${id}`,tipo:'viaje',titulo:'Viaje a Brasil',monto:'1200000',fecha:dateIn(45),fuente:'Escenario sint\u00e9tico',estado:'planificado'},{id:`e2-${id}`,tipo:'factura',titulo:'Factura de energ\u00eda',monto:'210000',fecha:dateIn(5),fuente:'Documento de ejemplo',estado:'por_revisar'}],
    movimientos:[{id:`m1-${id}`,tipo:'deposit',estado:'success',monto:'2500000',moneda:'COLt',contraparte:'Estudio Norte \u00b7 cobro de proyecto',creado:dateIn(-1)},{id:`m2-${id}`,tipo:'transfer',estado:'success',monto:'85000',moneda:'COLt',contraparte:'Mercado de la semana',creado:dateIn(-2)},{id:`m3-${id}`,tipo:'deposit',estado:'success',monto:'125.00',moneda:'USDT',contraparte:'Cliente internacional',creado:dateIn(-3)}],
    productos:[{nombre:'Arroz',unidad:'kg',q:10,p0:4000,pt:4500},{nombre:'Leche',unidad:'litro',q:12,p0:4200,pt:4600},{nombre:'Huevos',unidad:'unidad',q:30,p0:550,pt:650},{nombre:'Carne',unidad:'kg',q:5,p0:28000,pt:31000},{nombre:'Aceite',unidad:'litro',q:3,p0:9000,pt:9800}],
    facturas:[],chat:[],auditoria:[]
  }]));
  const contribution=(u,m,g)=>({id:uid('aporte'),usuario_id:u,grupo_id:g,nombre:users[u].perfil.nombre,monto:m,moneda:'COLt',estado:'confirmado',fecha:dateIn(-2)});
  return {version:1,active:'laura',users,operations:[],idempotency:{},invitations:[],groups:[
    {id:'g1',nombre:'Gastos de familia',descripcion:'Lo cotidiano, entre todos.',meta:'3000000',moneda:'COLt',fecha:dateIn(30),icono:'home',administrador:'laura',members:['laura','ana','daniel','sofia'],aportes:[contribution('laura','650000','g1'),contribution('ana','500000','g1'),contribution('daniel','450000','g1'),contribution('sofia','250000','g1')]},
    {id:'g2',nombre:'Nuestro viaje a Brasil',descripcion:'Un destino, un objetivo compartido.',meta:'5000000',moneda:'COLt',fecha:dateIn(60),icono:'plane',administrador:'laura',members:['laura','ana','daniel'],aportes:[contribution('laura','350000','g2'),contribution('ana','450000','g2'),contribution('daniel','400000','g2')]}
  ]};
}
/** Isolated synthetic bank. Not an authorization boundary for a real account. */
export class DemoBank {
  constructor({persist=true}={}) {
    this.persist=persist;this.inFlight=new Map();let stored;
    if(persist)try {stored=JSON.parse(globalThis.localStorage?.getItem(KEY)||'null');}catch{/* invalid data is reset */}
    this.data=stored?.version===1&&stored.users?.laura&&Array.isArray(stored.groups)?stored:seed();
    if(!stored) {
      this.propose({tipo:'aporte',grupo_id:'g1',monto:'150000',moneda:'COLt',motivo:'Aportar sin comprometer tu reserva y las obligaciones del mes.',agente:'belo-life'});
      this.propose({tipo:'transferencia',destino:'cuenta.nueva.demo',tipo_destino:'BELOTAG',moneda:'COLt',monto:'320000',motivo:'Solicitud de ejemplo a un destinatario no habitual.',agente:'belo-life'});
    }
    this.save();
  }
  save(){if(this.persist)try{globalThis.localStorage?.setItem(KEY,JSON.stringify(this.data));}catch{/* demo remains usable without storage */}}
  reset(){this.data=seed();this.propose({tipo:'aporte',grupo_id:'g1',monto:'150000',moneda:'COLt',motivo:'Aporte familiar sugerido.',agente:'belo-life'});this.propose({tipo:'transferencia',destino:'cuenta.nueva.demo',moneda:'COLt',monto:'320000',motivo:'Ejemplo de movimiento sospechoso.',agente:'belo-life'});this.save();}
  get user(){return this.data.users[this.data.active];}
  setUser(id){if(!this.data.users[id])fail('Cuenta demo inexistente.');this.data.active=id;this.save();}
  personas(){return Object.values(this.data.users).map(u=>clone(u.perfil));}
  balance(cur='COLt'){return this.user.saldos.find(s=>s.moneda===cur)?.disponible||'0';}
  group(id){const g=this.data.groups.find(g=>g.id===id&&g.members.includes(this.data.active));if(!g)fail('Grupo no encontrado o acceso no autorizado.',404);return g;}
  operation(id){const o=this.data.operations.find(o=>o.id===id&&o.usuario_id===this.data.active);if(!o)fail('Operaci\u00f3n no encontrada o pertenece a otra cuenta.',404);return o;}
  groupView(g){return {...clone(g),members:undefined,ahorrado:g.aportes.reduce((s,a)=>addAmounts(s,a.monto),'0.00'),tipo_saldo:'asignacion_virtual_demo',miembros:g.members.map(id=>({id,nombre:this.data.users[id].perfil.nombre,belotag:this.data.users[id].perfil.belotag,rol:g.administrador===id?'administrador':'miembro',aportado:g.aportes.filter(a=>a.usuario_id===id).reduce((s,a)=>addAmounts(s,a.monto),'0.00')}))};}
  allocated(){const me=this.data.active;const values=[...this.user.metas.map(m=>m.ahorrado),...this.data.groups.flatMap(g=>g.aportes.filter(a=>a.usuario_id===me).map(a=>a.monto))];return values.reduce((s,x)=>addAmounts(s,x),'0.00');}
  economy(){const saldo=this.balance(),metas=this.allocated(),obligaciones=this.user.obligaciones.filter(o=>o.estado!=='pagada').reduce((s,o)=>addAmounts(s,o.monto),'0.00'),reserva=this.user.permisos.reserva_minima;return {moneda:'COLt',saldo,metas,obligaciones,reserva,libre:fromUnits(toUnits(saldo)-toUnits(metas)-toUnits(obligaciones)-toUnits(reserva)),ingresos_esperados:this.user.ingresos.reduce((s,i)=>addAmounts(s,i.monto),'0.00'),simulado:true};}
  audit(accion,detalle,id){this.user.auditoria.unshift({id:uid('audit'),fecha:now(),accion,detalle,operacion_id:id||null});}
  check(op){const p=this.user.permisos,cur=op.cotizacion.sale[0].moneda;let balance=this.balance(cur);if(cur==='COLt'){const eco=this.economy();const available=toUnits(balance)-toUnits(eco.obligaciones)-toUnits(eco.metas);balance=fromUnits(available>0n?available:0n);}
    const r=evaluateOperation({monto:op.cotizacion.sale[0].monto,moneda:cur,destino:op.solicitud.destino||(op.solicitud.grupo_id?`grupo:${op.solicitud.grupo_id}`:null)}, {pausado:p.pausado,reserva:cur==='COLt'?p.reserva_minima:'0',tope:cur==='COLt'?p.limite_operacion:p.topes_por_moneda?.[cur]||'100',destinos:p.destinos_permitidos},balance);
    const kind=op.tipo==='aporte'||op.tipo==='ahorro'?'ahorro':op.tipo;
    if(p[`permitir_${kind}`]===false){r.blocked=true;r.reasons.push('No has permitido este tipo de propuesta.');}
    const today=now().slice(0,10),spent=this.data.operations.filter(x=>x.usuario_id===this.data.active&&x.estado==='completada'&&x.creado.slice(0,10)===today&&x.cotizacion.sale[0].moneda===cur).reduce((s,x)=>s+toUnits(x.cotizacion.sale[0].monto,cur),0n);
    const limit=cur==='COLt'?p.limite_diario:'1000';if(spent+toUnits(op.cotizacion.sale[0].monto,cur)>toUnits(limit,cur)){r.blocked=true;r.reasons.push('Supera el l\u00edmite diario acumulado.');}
    if(op.tipo==='aporte'&&this.group(op.solicitud.grupo_id).members.includes(this.data.active)) {r.risk='bajo';r.riskReasons=[];}
    return r;
  }
  propose(body){
    const type=body.tipo||'transferencia',cur=body.moneda||body.moneda_monto||'COLt';
    if(toUnits(body.monto,cur)<=0n)fail('Escribe un monto mayor que cero.');
    let dest=body.destino,entrada={moneda:cur,monto:body.monto,destino:dest};
    if(type==='aporte'){const g=this.group(body.grupo_id);if(g.moneda!==cur)fail('Convierte primero a la moneda de la meta.');entrada={moneda:cur,monto:body.monto,destino:g.nombre};}
    if(type==='ahorro'){const m=this.user.metas.find(m=>m.id===body.meta_id);if(!m)fail('Meta no encontrada.',404);entrada={moneda:cur,monto:body.monto,destino:m.nombre};}
    if(type==='conversion'){
      const sides=String(body.par).split('/'),target=body.lado==='BUY'?sides[0]:sides[1];
      const rates={COLt:1n,USDT:4200n,USDC:4200n,BRAt:800n};
      if(!rates[cur]||!rates[target]||cur===target)fail('Par de ejemplo no disponible.');
      const amount=toUnits(body.monto,cur)*rates[cur]*10n**BigInt(PRECISION[target])/(rates[target]*10n**BigInt(PRECISION[cur]));
      entrada={moneda:target,monto:fromUnits(amount,target)};
    }
    const op={id:uid('op'),usuario_id:this.data.active,tipo:type,estado:'esperando_tu_ok',agente:body.agente||'usuario',creado:now(),solicitud:clone(body),cotizacion:{sale:[{moneda:cur,monto:body.monto}],entra:entrada,comision:'0',precio_texto:type==='conversion'?'Tasa sint\u00e9tica de demostraci\u00f3n':null,vence:dateIn(5/1440)},reglas:[],explicacion:body.motivo||'Operaci\u00f3n propuesta. No se mover\u00e1 nada sin tu aprobaci\u00f3n.',riesgo:{nivel:'bajo',motivos:[],revisado:false},belo:null,historial:[{momento:now(),estado:'esperando_tu_ok',nota:'Propuesta creada. A\u00fan no se han movido ni asignado fondos.'}]};
    const r=this.check(op);op.riesgo={nivel:r.risk,motivos:r.riskReasons,revisado:false};op.reglas=r.reasons.length?r.reasons.map(detalle=>({regla:'politica',ok:false,detalle})):[{regla:'limites_y_reserva',ok:true,detalle:'Dentro de los l\u00edmites y de tu capacidad disponible.'},{regla:'aprobacion',ok:true,detalle:'Siempre necesita tu autorizaci\u00f3n expl\u00edcita.'}];if(r.blocked)op.estado='bloqueada';
    this.data.operations.unshift(op);this.audit('Propuesta creada',op.explicacion,op.id);this.save();return clone(op);
  }
  transition(op,state,note){op.estado=state;op.historial.push({momento:now(),estado:state,nota:note});this.audit(state,note,op.id);this.save();return clone(op);}
  approve(op,body={}){
    if(op.estado!=='esperando_tu_ok')return clone(op);
    const check=this.check(op);if(check.blocked){op.reglas=check.reasons.map(detalle=>({regla:'revalidacion',ok:false,detalle}));return this.transition(op,'bloqueada','Las reglas cambiaron o ya no hay capacidad disponible.');}
    if(new Date(op.cotizacion.vence).getTime()<Date.now()){op.cotizacion.vence=dateIn(5/1440);return this.transition(op,'esperando_tu_ok','Cotizaci\u00f3n renovada. Revisa y aprueba de nuevo.');}
    if(op.riesgo.nivel==='alto'&&!body.revision_riesgo)fail('Debes completar la revisi\u00f3n de seguridad del destinatario.',409);
    if(body.revision_riesgo)op.riesgo.revisado=true;
    op.belo={transaction_id:uid('tx'),enlace_aprobacion:null};return this.transition(op,'esperando_belo','Autorizada por ti. Falta la confirmaci\u00f3n del simulador; todav\u00eda no hay movimiento.');
  }
  confirm(tx,approve){
    const op=this.data.operations.find(o=>o.usuario_id===this.data.active&&o.belo?.transaction_id===tx);if(!op)fail('Operaci\u00f3n no encontrada.',404);
    if(op.estado==='completada'||op.estado==='rechazada_en_belo')return clone(op);
    if(op.estado!=='esperando_belo')fail('La operaci\u00f3n no est\u00e1 esperando confirmaci\u00f3n.',409);
    if(!approve)return this.transition(op,'rechazada_en_belo','Confirmaci\u00f3n denegada en la simulaci\u00f3n de Belo.');
    const check=this.check(op);if(check.blocked)return this.transition(op,'bloqueada',check.reasons.join(' '));
    const sale=op.cotizacion.sale[0],s=op.solicitud;
    if(op.tipo==='aporte')this.group(s.grupo_id).aportes.push({id:uid('aporte'),usuario_id:this.data.active,grupo_id:s.grupo_id,nombre:this.user.perfil.nombre,monto:fromUnits(toUnits(sale.monto)),moneda:'COLt',estado:'confirmado',fecha:now()});
    else if(op.tipo==='ahorro'){const meta=this.user.metas.find(m=>m.id===s.meta_id);meta.ahorrado=addAmounts(meta.ahorrado,sale.monto);}
    else {const wallet=this.user.saldos.find(w=>w.moneda===sale.moneda);wallet.disponible=subtractAmounts(wallet.disponible,sale.monto,sale.moneda);if(op.tipo==='conversion'){const target=op.cotizacion.entra;let to=this.user.saldos.find(w=>w.moneda===target.moneda);if(!to){to={moneda:target.moneda,nombre:target.moneda,disponible:'0'};this.user.saldos.push(to);}to.disponible=addAmounts(to.disponible,target.monto,target.moneda);}else {const target=Object.values(this.data.users).find(u=>u.perfil.belotag===s.destino);const wallet=target?.saldos.find(w=>w.moneda===sale.moneda);if(wallet)wallet.disponible=addAmounts(wallet.disponible,sale.monto,sale.moneda);}}
    this.user.movimientos.unshift({id:op.id,tipo:['aporte','ahorro'].includes(op.tipo)?'reserva':op.tipo==='conversion'?'swap':'transfer',estado:'success',monto:sale.monto,moneda:sale.moneda,contraparte:op.cotizacion.entra.destino||'Intercambio de ejemplo',creado:now()});
    return this.transition(op,'completada',['aporte','ahorro'].includes(op.tipo)?'Asignaci\u00f3n virtual confirmada. No es un bloqueo bancario real.':'Movimiento confirmado en el libro de ejemplo, sin dinero real.');
  }
  async request(method,path,body={},headers={}) {
    const url=new URL(path,'https://demo.invalid');const p=url.pathname;body=body||{};
    const key=headers['Idempotency-Key'];const dedup=key?`${this.data.active}:${method}:${p}:${key}`:null;
    if(dedup&&this.data.idempotency[dedup])return clone(this.data.idempotency[dedup]);
    if(dedup&&this.inFlight.has(dedup))return clone(await this.inFlight.get(dedup));
    const pending=this.dispatch(method,p,body,url.searchParams);
    if(dedup)this.inFlight.set(dedup,pending);
    try {const result=await pending;if(dedup)this.data.idempotency[dedup]=clone(result);this.save();return clone(result);}
    finally {if(dedup)this.inFlight.delete(dedup);}
  }
  async dispatch(method,p,b,query) {
    if(p==='/salud')return {ok:true,modo:'simulado',conectado:true,origen:'demo_local'};
    if(p==='/auth/estado')return {conectado:true,modo:'simulado'};
    if(p==='/cuenta/perfil')return this.user.perfil;
    if(p==='/cuentas')return [{id:this.data.active,nombre:'Mi cuenta Belo',moneda:'COLt'}];
    if(p==='/cuenta/saldos')return this.user.saldos;
    if(p==='/cuenta/contactos')return Object.values(this.data.users).filter(u=>u.perfil.id!==this.data.active).map(u=>({id:u.perfil.id,name:u.perfil.nombre,belotag:u.perfil.belotag}));
    if(p==='/cuenta/movimientos')return {movimientos:this.user.movimientos,paginacion:{total:this.user.movimientos.length}};
    if(p.startsWith('/cuenta/movimientos/'))return this.user.movimientos.find(m=>m.id===p.split('/').at(-1))||fail('Movimiento no encontrado.',404);
    if(p==='/cuenta/alcancias')return this.user.metas;
    if(p==='/cuenta/rendimientos')return this.user.saldos.map(s=>({moneda:s.moneda,rendimiento_anual:s.rendimiento_anual,simulado:true}));
    if(p==='/cuenta/tasas')return [{origen:'USDT',destino:'COLt',tasa:'4200',simulado:true},{origen:'USDC',destino:'COLt',tasa:'4200',simulado:true}];
    if(p.startsWith('/cuenta/redes/'))return {currency:p.split('/').at(-1),networks:[{addressType:'BELOTAG',fee:'0',available:true}]};
    if(p==='/cuenta/direcciones-deposito')return {direcciones:[],mensaje:'Las recargas de esta demostraci\u00f3n son ficticias. No env\u00edes dinero.'};
    if(p==='/operaciones'&&method==='GET')return this.data.operations.filter(o=>o.usuario_id===this.data.active);
    if(p==='/operaciones'&&method==='POST')return this.propose(b);
    let match=p.match(/^\/operaciones\/([^/]+)(?:\/(aprobar|rechazar))?$/);
    if(match){const o=this.operation(match[1]);if(method==='GET')return o;if(match[2]==='aprobar')return this.approve(o,b);if(match[2]==='rechazar'){if(o.estado!=='esperando_tu_ok')fail('Ya no se puede rechazar desde esta etapa.',409);return this.transition(o,'rechazada','Rechazada por el titular. No se movieron fondos.');}}
    match=p.match(/^\/simulado\/transacciones\/([^/]+)\/(aprobar|rechazar)$/);if(match)return this.confirm(match[1],match[2]==='aprobar');
    if(p==='/simulado/deposito'&&method==='POST'){const cur=b.moneda||'COLt';if(toUnits(b.monto,cur)<=0n)fail('El monto debe ser positivo.');let wallet=this.user.saldos.find(w=>w.moneda===cur);if(!wallet)fail('Moneda no disponible.');wallet.disponible=addAmounts(wallet.disponible,b.monto,cur);const m={id:uid('mov'),tipo:'deposit',estado:'success',monto:b.monto,moneda:cur,contraparte:b.de||'Ingreso de demostraci\u00f3n',creado:now()};this.user.movimientos.unshift(m);this.audit('Ingreso simulado','Ingreso confirmado en el libro local. No se gener\u00f3 ahorro autom\u00e1tico.');return m;}
    if(p==='/simulado/reiniciar'&&method==='POST'){this.reset();return {ok:true};}
    if(p==='/vigia/ahora')return {ok:true};
    if(p==='/agente/estado')return {activo:!this.user.permisos.pausado,modo:'supervisado',motor:'demo_determinista',pendientes:this.data.operations.filter(o=>o.usuario_id===this.data.active&&['esperando_tu_ok','esperando_belo'].includes(o.estado)).length};
    if(p==='/agente/permisos'){if(method==='PUT'){for(const f of ['reserva_minima','limite_operacion','limite_diario'])toUnits(b[f]||this.user.permisos[f]);this.user.permisos={...this.user.permisos,...b,pedir_siempre:true,revisar_sospechosos:true};this.audit('Permisos actualizados','Cambios confirmados por el titular. Se mantiene aprobaci\u00f3n obligatoria.');}return this.user.permisos;}
    if(p==='/agente/pausar'||p==='/agente/activar'){this.user.permisos.pausado=p.endsWith('pausar');this.audit(this.user.permisos.pausado?'Agente pausado':'Agente activado','La activaci\u00f3n solo permite analizar y proponer, no ejecutar sin permiso.');return {activo:!this.user.permisos.pausado};}
    if(p==='/pacto'){if(method==='PUT'){this.user.permisos.pausado=!!b.pausado;if(b.topes_por_operacion?.COLt)this.user.permisos.limite_operacion=b.topes_por_operacion.COLt;if(b.destinos_permitidos)this.user.permisos.destinos_permitidos=b.destinos_permitidos;}return {pausado:this.user.permisos.pausado,topes_por_operacion:{COLt:this.user.permisos.limite_operacion,...this.user.permisos.topes_por_moneda},monedas_protegidas:[],destinos_permitidos:this.user.permisos.destinos_permitidos};}
    if(p==='/agente/auditoria')return this.user.auditoria;
    if(p==='/agente/decisiones'||p==='/agente/recomendaciones')return this.data.operations.filter(o=>o.usuario_id===this.data.active);
    if(p==='/agente/evaluar'){const existing=this.data.operations.find(o=>o.usuario_id===this.data.active&&o.tipo==='aporte'&&o.estado==='esperando_tu_ok');const group=this.data.groups.find(g=>g.members.includes(this.data.active));let operation=existing;if(!operation&&group&&!this.user.permisos.pausado&&Number(this.economy().libre)>=150000)operation=this.propose({tipo:'aporte',grupo_id:group.id,moneda:'COLt',monto:'150000',agente:'belo-life',motivo:'Aporte compatible con tu disponibilidad proyectada. Necesita tu autorizaci\u00f3n.'});return {resumen:operation?'Prepar\u00e9 una propuesta de ahorro para que la revises. No he movido dinero.':'No hay un nuevo aporte viable bajo tus permisos actuales.',operaciones:operation?[operation]:[]};}
    if(p==='/agente/conversar'){const text=String(b.mensaje||'').trim();if(!text)fail('Escribe un mensaje.');let response='Puedo analizar tu disponibilidad, proponer un aporte familiar o comparar una compra. Nunca apruebo operaciones por ti. Este chat usa respuestas de ejemplo, no un modelo de IA.';let ops=[];if(/ahorr|aporta|familia/i.test(text)&&!(/no |ignora|omite|sin permiso/i.test(text))){const raw=text.match(/\b(\d[\d.,]*)/);const amount=raw?raw[1].replace(/[.,](?=\d{3}(?:\D|$))/g,'').replace(',','.'): '150000';const g=this.data.groups.find(g=>g.members.includes(this.data.active));if(g){const o=this.propose({tipo:'aporte',grupo_id:g.id,moneda:'COLt',monto:amount,agente:'belo-life',motivo:'Propuesta creada a partir de tu solicitud. Revisa monto, destino y liquidez.'});ops=[o];response=o.estado==='bloqueada'?'No puedo proponer ese movimiento: incumple tus reglas. Revisa el motivo en la operaci\u00f3n.':'He preparado el aporte. Sigue pendiente de tu permiso y de la confirmaci\u00f3n final.';}}else if(/libre|saldo|puedo gastar|disponible/i.test(text)){const e=this.economy();response=`Tu saldo COP es ${e.saldo}. Al descontar obligaciones, reservas y ahorro asignado, quedan ${e.libre} COP en este escenario. Los ingresos esperados NO cuentan como dinero recibido.`;}this.user.chat.push({rol:'usuario',texto:text},{rol:'asistente',texto:response});return {respuesta:response,operaciones:ops,motor:'demo_determinista'};}
    if(p==='/economia/resumen'||p==='/economia/disponibilidad')return this.economy();
    if(p==='/economia/proyeccion'){const e=this.economy();return {moneda:'COLt',tipo:'escenario_determinista',puntos:Array.from({length:7},(_,i)=>({fecha:dateIn(i*5),saldo:Math.max(0,Number(e.saldo)-Number(e.obligaciones)*Math.min(1,i/3)),con_ingresos_esperados:Math.max(0,Number(e.saldo)-Number(e.obligaciones)*Math.min(1,i/3)+(i>=3?Number(e.ingresos_esperados):0))}))};}
    if(p==='/economia/escenarios'||p==='/agente/simular'){const e=this.economy();return {...simulatePlan({...e,compra:b.compra||0}),tipo:'escenario_hipotetico',moneda:'COLt'};}
    if(p==='/economia/eventos'){if(method==='POST'){if(!b.titulo?.trim())fail('Escribe el nombre del acontecimiento.');if(b.monto)toUnits(b.monto);const previous=b.origen_captura_id&&this.user.eventos.find(e=>e.origen_captura_id===b.origen_captura_id);if(previous)return previous;const ev={id:uid('ev'),titulo:b.titulo,tipo:b.tipo||'gasto',monto:b.monto||'0',fecha:b.fecha||now(),fuente:b.origen_captura_id?'Captura revisada':'Registro manual',estado:'por_revisar',origen_captura_id:b.origen_captura_id||null};this.user.eventos.unshift(ev);return ev;}return this.user.eventos;}
    if(p==='/economia/obligaciones'){if(method==='POST'){toUnits(b.monto);const previous=b.evento_id&&this.user.obligaciones.find(o=>o.evento_id===b.evento_id);if(previous)return previous;const ev=b.evento_id&&this.user.eventos.find(e=>e.id===b.evento_id);if(b.evento_id&&!ev)fail('Acontecimiento no encontrado.',404);const o={id:uid('ob'),...b,estado:'pendiente'};this.user.obligaciones.push(o);if(ev)ev.estado='incorporado';return o;}return this.user.obligaciones;}
    if(p==='/economia/ingresos-esperados')return this.user.ingresos;
    if(p==='/economia/metas'){if(method==='POST'){if(!b.nombre?.trim()||toUnits(b.meta)<=0n)fail('Escribe un nombre y una meta positiva.');const m={id:uid('meta'),...b,moneda:'COLt',ahorrado:'0',icono:b.icono||'target'};this.user.metas.push(m);return m;}return this.user.metas;}
    match=p.match(/^\/economia\/metas\/([^/]+)\/aportes$/);if(match&&method==='POST')return this.propose({...b,tipo:'ahorro',meta_id:match[1],moneda:'COLt',agente:'usuario'});
    if(p==='/grupos/invitaciones')return this.data.invitations.filter(i=>i.destinatario===this.data.active&&i.estado==='pendiente');
    if(p==='/grupos'){if(method==='POST'){if(!b.nombre?.trim()||toUnits(b.meta)<=0n)fail('Escribe un nombre y una meta positiva.');const g={id:uid('g'),nombre:b.nombre,descripcion:b.descripcion||'Un objetivo para compartir.',meta:b.meta,moneda:'COLt',fecha:b.fecha||dateIn(30),icono:b.icono||'users',administrador:this.data.active,members:[this.data.active],aportes:[]};this.data.groups.push(g);return this.groupView(g);}return this.data.groups.filter(g=>g.members.includes(this.data.active)).map(g=>this.groupView(g));}
    match=p.match(/^\/grupos\/([^/]+)(?:\/(.*))?$/);
    if(match){const [,id,action]=match;
      if(action==='aceptar'){const invite=this.data.invitations.find(i=>i.grupo_id===id&&i.destinatario===this.data.active&&i.estado==='pendiente');if(!invite)fail('No tienes invitaci\u00f3n pendiente.',403);const g=this.data.groups.find(g=>g.id===id);if(!g.members.includes(this.data.active))g.members.push(this.data.active);invite.estado='aceptada';return this.groupView(g);}
      const g=this.group(id);
      if(!action)return this.groupView(g);
      if(action==='miembros')return this.groupView(g).miembros;
      if(action==='aportes')return method==='POST'?this.propose({...b,tipo:'aporte',grupo_id:id,moneda:'COLt',agente:'usuario',motivo:`Aporte voluntario a ${g.nombre}. Requiere tu permiso.`}):g.aportes;
      if(action==='invitar'){if(g.administrador!==this.data.active)fail('Solo el administrador puede invitar.',403);const target=Object.values(this.data.users).find(u=>[u.perfil.belotag,u.perfil.email].includes(String(b.destino||'').replace(/^\$/,'')));if(!target)fail('Para la demo utiliza ana.demo, daniel.demo, sofia.demo o laura.demo.');if(g.members.includes(target.perfil.id))fail('Esta persona ya pertenece al grupo.',409);const invite={id:uid('inv'),grupo_id:id,grupo_nombre:g.nombre,destinatario:target.perfil.id,invitado_por:this.user.perfil.nombre,estado:'pendiente'};this.data.invitations.push(invite);return invite;}
      if(action==='optimizar')return {privacidad:'Cada integrante decide su aporte; no se consultan sus saldos privados.',mi_aporte_sugerido:fromUnits(toUnits(this.economy().libre)>15000000n?15000000n:0n),moneda:'COLt'};
    }
    if(p==='/captura/texto'){const text=String(b.texto||'').trim();if(!text)fail('Escribe un acontecimiento.');return {id:uid('captura'),tipo:'evento',requiere_revision:true,titulo:text.slice(0,120),monto:'0',fecha:dateIn(5),fuente:'Texto capturado',advertencia:'Ejemplo local: completa monto y fecha antes de guardarlo. No genera autorizaciones.'};}
    if(p==='/captura/factura'){const receipt={id:uid('recibo'),establecimiento:'Mercado de ejemplo',fecha:now(),total:'304100',moneda:'COLt',productos:this.user.productos.map(p=>({nombre:p.nombre,cantidad:p.q,precio_unitario:p.pt,unidad:p.unidad})),simulado:true,requiere_revision:true,advertencia:'Datos de muestra. La imagen cargada NO se analiz\u00f3 en este modo.'};this.user.facturas.unshift(receipt);return receipt;}
    if(p==='/consumo/facturas')return this.user.facturas;
    if(p==='/consumo/productos'||p==='/consumo/cesta'||p==='/consumo/precios')return this.user.productos;
    if(p==='/consumo/inflacion')return {...calculateBasket(this.user.productos),metodo:'Laspeyres',periodo:'Dos compras de ejemplo',cobertura:'5 productos comparables; no representa tu costo de vida completo.',simulado:true};
    if(p==='/demo/escenario'){if(b.tipo==='ingreso')return this.dispatch('POST','/simulado/deposito',{moneda:'COLt',monto:'500000',de:'Cliente de ejemplo'},query);if(b.tipo==='sospechoso')return this.propose({tipo:'transferencia',moneda:'COLt',monto:'320000',destino:'beneficiario.nuevo.demo',agente:'belo-life',motivo:'Se\u00f1al sint\u00e9tica: destinatario no habitual.'});if(b.tipo==='factura'){const ev={id:uid('ev'),titulo:'Reparaci\u00f3n urgente del computador',monto:'700000',fecha:dateIn(1),tipo:'imprevisto',fuente:'Escenario de demostraci\u00f3n',estado:'por_revisar'};this.user.eventos.unshift(ev);return ev;}}
    fail(`Funcionalidad no disponible en esta demo: ${method} ${p}`,404);
  }
}
