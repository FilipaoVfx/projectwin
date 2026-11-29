"""UI guardrails with a deliberately interrupted request; no real bank account."""
import json,os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_bridge import boot,http
OUT=Path(os.environ.get('QA_OUT','qa-guards'));OUT.mkdir(parents=True,exist_ok=True)
checks=[]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
 page=b.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(5000)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)));calls=boot(page);calls.clear()
 page.evaluate('location.hash="inicio"');page.wait_for_timeout(400)
 # Inject a lost HTTP response at the boundary; the application must not retry it.
 page.evaluate('''() => {window.__savedTransport=window.__qa_local_http;window.__failedWrites=0;window.__qa_local_http=(payload)=>{
 if(String(payload.url).endsWith('/operaciones')&&payload.method==='POST'){window.__failedWrites++;return Promise.reject(new TypeError('QA simulated lost connection'));}
 return window.__savedTransport(payload);};}''')
 page.locator('[data-action="transfer"]').click();page.locator('input[name="destino"]').fill('ana.demo')
 page.locator('input[name="monto"]').fill('1000');page.locator('input[name="motivo"]').fill('QA loss')
 submit=page.locator('form[data-form="transfer"] button[type="submit"]');submit.click();page.wait_for_timeout(200)
 expect(page.locator('#modal-feedback')).to_contain_text('No repitas')
 submit.click();page.wait_for_timeout(200);assert page.evaluate('window.__failedWrites')==1
 page.get_by_role('button',name='Cerrar ventana').click();page.locator('[data-action="review-uncertainty"]').click();page.wait_for_timeout(300)
 ack=page.locator('form[data-form="acknowledge-uncertainty"]');expect(ack).to_be_visible()
 ack.locator('button[type="submit"]').click();expect(ack).to_be_visible()
 ack.locator('input[name="consent"]').check();ack.locator('button[type="submit"]').click();page.wait_for_timeout(200)
 assert page.evaluate('window.__failedWrites')==1
 page.evaluate('() => {window.__qa_local_http=window.__savedTransport;}')
 checks.append('Uncertain write stops further mutations; explicit review unlocks new actions without resending')
 page.evaluate('location.hash="captura"');page.wait_for_timeout(400)
 before=(len(http('/consumo/facturas')),len(http('/economia/eventos')))
 page.locator('#receipt-file').set_input_files({'name':'qa.png','mimeType':'image/png','buffer':b'not-a-real-receipt'})
 form=page.locator('form[data-form="receipt"]');form.locator('button[type="submit"]').click();page.wait_for_timeout(200)
 assert not any(c['path']=='/captura/factura' for c in calls)
 form.locator('input[name="consent"]').check();form.locator('button[type="submit"]').click();page.wait_for_timeout(500)
 assert any(c['path']=='/captura/factura' and c['status']==503 for c in calls)
 after=(len(http('/consumo/facturas')),len(http('/economia/eventos')));assert before==after
 assert not page.get_by_role('heading',name='Comprobante registrado',exact=True).count()
 checks.append('Without an IA provider the API returns 503; the UI never invents an extraction or a stored receipt')
 assert not errors,errors
 (OUT/'report.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'page_errors':errors,'expected_http_errors':[c for c in calls if c['status']>=400]},indent=2))
 b.close();print(json.dumps({'passed':len(checks),'checks':checks},indent=2))
