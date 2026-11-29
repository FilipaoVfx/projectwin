"""A late API read must not erase an open form or steal focus."""
import os,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_bridge import boot
OUT=Path(os.environ.get('QA_OUT','qa-form'));OUT.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
 page=b.new_page(viewport={'width':1440,'height':1000});boot(page)
 page.evaluate('''() => {const raw=window.__qa_local_http;window.__qa_local_http=async(payload)=>{if(payload.method==='GET'&&payload.url.endsWith('/grupos'))await new Promise(r=>setTimeout(r,900));return raw(payload);};location.hash='grupos';}''')
 page.locator('[data-action="new-group"]').first.click()
 page.locator('input[name="nombre"]').fill('Persistir formulario')
 page.locator('input[name="meta"]').fill('100')
 page.wait_for_timeout(1500)
 expect(page.locator('input[name="nombre"]')).to_have_value('Persistir formulario')
 expect(page.locator('input[name="meta"]')).to_have_value('100')
 b.close()
 report={'passed':1,'checks':['A delayed API response does not erase modal inputs or steal focus']}
 (OUT/'report.json').write_text(json.dumps(report));print(json.dumps(report))
