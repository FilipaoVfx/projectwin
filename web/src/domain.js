/** Money calculations use integer minor units. Numbers are only used for charts/display. */
export const PRECISION = {COLt:2, COP:2, USDT:6, USDC:6, BRAt:2, ARGt:2, BTC:8, ETH:8};
export function toUnits(value, currency='COLt') {
  const text=String(value), places=PRECISION[currency] ?? 2;
  if(!/^\d{1,15}(\.\d+)?$/.test(text)) throw new Error('Monto no v\u00e1lido. Usa un n\u00famero positivo sin separadores de miles.');
  const [whole, rawFraction='']=text.split('.');
  const fraction=rawFraction.replace(/0+$/,'');
  if(fraction.length>places) throw new Error(`La moneda admite hasta ${places} decimales.`);
  return BigInt(whole)*10n**BigInt(places)+BigInt(fraction.padEnd(places,'0')||'0');
}
export function fromUnits(units,currency='COLt') {
  const places=PRECISION[currency] ?? 2, sign=units<0n?'-':'', positive=units<0n?-units:units;
  const text=positive.toString().padStart(places+1,'0');
  return places?`${sign}${text.slice(0,-places)}.${text.slice(-places)}`:`${sign}${text}`;
}
export function addAmounts(a,b,currency='COLt') {return fromUnits(toUnits(a,currency)+toUnits(b,currency),currency);}
export function subtractAmounts(a,b,currency='COLt') {return fromUnits(toUnits(a,currency)-toUnits(b,currency),currency);}
export function evaluateOperation(op,policy,balance) {
  const cur=op.moneda||'COLt', amount=toUnits(op.monto,cur), fee=toUnits(op.comision||'0',cur), available=toUnits(balance,cur);
  const reserve=toUnits(policy.reserva||'0',cur), top=toUnits(policy.tope||'999999999999',cur);
  const reasons=[];
  if(amount<=0n) reasons.push('El monto debe ser mayor que cero.');
  if(policy.pausado) reasons.push('El agente est\u00e1 pausado.');
  if(amount+fee>top) reasons.push('Supera el l\u00edmite por operaci\u00f3n.');
  if(available-amount-fee<reserve) reasons.push('Compromete tu reserva o tus obligaciones protegidas.');
  const unknown=Boolean(op.destino && !(policy.destinos||[]).includes(op.destino));
  return {blocked:reasons.length>0,reasons,risk:unknown?'alto':'bajo',riskReasons:unknown?['Beneficiario no habitual. Verifica su identidad antes de autorizar.']:[],requiresApproval:true};
}
export function calculateBasket(items) {
  if(!items.length) throw new Error('Faltan productos comparables.');
  let base=0,current=0;
  for(const i of items) {
    if(![i.p0,i.pt,i.q].every(x=>Number.isFinite(Number(x))&&Number(x)>0)) throw new Error('Precios y cantidades deben ser positivos y comparables.');
    base+=Number(i.p0)*Number(i.q); current+=Number(i.pt)*Number(i.q);
  }
  return {base,current,change:(current/base-1)*100,products:items.length};
}
export function simulatePlan({saldo,obligaciones,reserva,metas,compra}) {
  const values=[saldo,obligaciones,reserva,metas,compra].map(Number);
  if(values.some(v=>!Number.isFinite(v)||v<0)) throw new Error('Los valores del escenario deben ser positivos.');
  const [s,o,r,m,c]=values, libreAntes=s-o-r-m, deficit=Math.max(0,c-Math.max(0,libreAntes));
  return {libreAntes,libreDespues:libreAntes-c,deficit,metaAjustada:Math.max(0,m-deficit),viable:s-o-r>=c,compra:c};
}
export function safeUrl(value,allowLocal=false) {
  try {
    const u=new URL(value);
    if(u.username||u.password) return null;
    if(u.protocol==='https:'||(allowLocal&&u.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(u.hostname))) return u.href;
  } catch { /* reject malformed links */ }
  return null;
}
export function money(value,currency='COLt',digits) {
  const n=Number(value); if(value==null||value===''||!Number.isFinite(n)) return '\u2014';
  const fiat=currency==='COLt'||currency==='COP';
  return (fiat?'$ ':'')+new Intl.NumberFormat('es-CO',{minimumFractionDigits:digits??(fiat?0:2),maximumFractionDigits:digits??(fiat?0:2)}).format(n);
}
export function labelCurrency(currency) {return currency==='COLt'?'COP':currency==='BRAt'?'BRL':currency;}
export function escapeHtml(value) {return String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
export function uid(prefix='id') {return `${prefix}_${globalThis.crypto?.randomUUID?.()||`${Date.now()}_${Math.random().toString(16).slice(2)}`}`;}
export function clone(value) {return JSON.parse(JSON.stringify(value));}
export function quoteFingerprint(op) {return JSON.stringify({sale:op.cotizacion?.sale,entra:op.cotizacion?.entra,comision:op.cotizacion?.comision,riesgo:op.riesgo?.nivel});}
export function dayLabel(date) {try {return new Intl.DateTimeFormat('es-CO',{day:'numeric',month:'short',timeZone:'America/Bogota'}).format(new Date(/^\d{4}-\d{2}-\d{2}$/.test(String(date))?date+'T12:00:00Z':date));} catch{return '';}}
