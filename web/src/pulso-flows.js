import {toUnits,addAmounts,money,labelCurrency} from './domain.js';

// API balances may retain sub-cent fractions after an exchange. Compare ledger
// values at an exact common scale, while input validation still uses toUnits.
function ledgerUnits(value){
 const text=String(value??'').trim();
 if(!/^\d{1,40}(?:\.\d{1,18})?$/.test(text))throw new Error('El servidor devolvio un saldo decimal no valido. No se aprobo el aporte.');
 const [whole,fraction='']=text.split('.');
 return BigInt(whole)*10n**18n+BigInt(fraction.padEnd(18,'0'));
}
async function checkUnallocated(api,amount,currency){
 const [balances,goals,groups]=await Promise.all([api.request('/cuenta/saldos'),api.request('/economia/metas'),api.request('/grupos')]);
 const wallet=balances.find(x=>x.moneda===currency);
 if(!wallet)throw new Error('No se encontro saldo confirmado en la moneda del aporte.');
 let assigned=0n;
 for(const g of goals.filter(g=>g.moneda===currency))assigned+=ledgerUnits(g.ahorrado||'0');
 for(const g of groups.filter(g=>g.moneda===currency&&g.custodio_soy_yo))assigned+=ledgerUnits(g.ahorrado??g.saldo??'0');
 if(ledgerUnits(amount)>ledgerUnits(wallet.disponible)-assigned)throw new Error(`No alcanza el saldo no asignado en ${labelCurrency(currency)}. Revisa las metas y los fondos en custodia antes de apartar mas dinero.`);
}
/** A front-end preflight, not an atomic bank reservation. Server must enforce the same rules in production. */
export async function confirmBookEntry(api,p,consent,idempotencyKey){
 if(consent!==true)throw new Error('Confirma tu autorizacion antes de registrar el aporte.');
 if(api.mode!=='api')throw new Error('Este flujo pertenece a la conexion API.');
 if(!['group','personal'].includes(p.target))throw new Error('Tipo de aporte no permitido.');
 if(toUnits(p.monto,p.moneda)<=0n)throw new Error('El aporte debe ser positivo.');
 if(p.target==='personal'){
  const goals=await api.request('/economia/metas'),current=goals.find(g=>g.id===p.id);
  if(!current||current.moneda!==p.moneda||toUnits(current.ahorrado||'0',p.moneda)!==toUnits(p.base_ahorrado||'0',p.moneda))throw new Error('La meta cambio. Revisa de nuevo el aporte antes de confirmar.');
  await checkUnallocated(api,p.monto,p.moneda);
  const expected=addAmounts(current.ahorrado||'0',p.monto,p.moneda);
  const meta=await api.request(`/economia/metas/${encodeURIComponent(p.id)}`,{method:'PUT',body:{ahorrado:expected},idempotencyKey});
  if(!meta||toUnits(meta.ahorrado,p.moneda)!==toUnits(expected,p.moneda)){const error=new Error('El backend no confirmo el monto esperado. Revisa la meta antes de repetir.');error.uncertain=true;throw error;}
  return {meta,mensaje:`Apartado contable de ${money(p.monto,p.moneda)} ${labelCurrency(p.moneda)} registrado. No se movio dinero.`};
 }
 const group=await api.request(`/grupos/${encodeURIComponent(p.id)}`);
 if(group.moneda!==p.moneda||group.custodio_soy_yo!==p.custodio||group.custodio_belotag!==p.custodio_belotag)throw new Error('La moneda o el custodio cambio. Revisa el grupo antes de confirmar.');
 const me=group.miembros?.find(m=>m.es_yo);
 if(!me||me.estado!=='activo')throw new Error('La cuenta conectada no es un integrante activo.');
 // Pulso rounds group book amounts to 2 decimals even for digital currencies.
 toUnits(p.monto,'COLt');
 await checkUnallocated(api,p.monto,p.moneda);
 const result=await api.request(`/grupos/${encodeURIComponent(p.id)}/aportes`,{method:'POST',body:{monto:p.monto,nota:p.motivo||'Aporte confirmado desde la web'},idempotencyKey});
 if(!result.aporte?.id){const error=new Error('No se obtuvo un identificador de aporte. Revisa el libro antes de repetir.');error.uncertain=true;throw error;}
 if(result.aporte.operacion_id)return {...result,operacion:await api.request(`/operaciones/${encodeURIComponent(result.aporte.operacion_id)}`)};
 return result;
}

/** The backend acceptance may mutate a savings book immediately: verify before POST. */
export async function acceptReviewedRecommendation(api,previous,consent,idempotencyKey){
 if(consent!==true)throw new Error('Debes autorizar el cambio descrito.');
 const rec=(await api.request('/agente/recomendaciones')).find(x=>x.id===previous.id);
 if(!rec||rec.estado!=='pendiente'||JSON.stringify(rec.accion)!==JSON.stringify(previous.accion))throw new Error('La recomendacion cambio. Actualiza y revisala otra vez.');
 if(rec.accion?.tipo==='registrar_ahorro'){
  const a=rec.accion,g=(await api.request('/economia/metas')).find(x=>x.id===a.meta_id);
  if(!g||g.moneda!==a.moneda)throw new Error('Revisa la meta y la moneda antes de aceptar.');
  if(toUnits(a.monto,a.moneda)<=0n)throw new Error('El monto recomendado debe ser positivo.');
  await checkUnallocated(api,a.monto,a.moneda);
 }
 return api.request(`/agente/recomendaciones/${encodeURIComponent(rec.id)}/aceptar`,{method:'POST',body:{},idempotencyKey});
}
