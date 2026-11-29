"""Run only against a disposable simulated API. See docs/QA.md."""
import os,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_bridge import boot,http,API
OUT=Path(os.environ.get('QA_OUT','qa-api'));OUT.mkdir(parents=True,exist_ok=True)
results=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1100});page.set_default_timeout(5000)
    errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
    calls=boot(page);calls.clear()
    def route(name):page.evaluate('(name)=>location.hash=name',name);page.wait_for_timeout(350)
    def close():page.get_by_role('button',name='Cerrar ventana').click();page.wait_for_timeout(100)
    def modal():return page.get_by_role('dialog')
    routes=['inicio','fondos','recargar','actividad','agente','grupos','economia','captura','inflacion','mas','configuracion']
    for r in routes:
        route(r)
        assert not page.locator('main .empty-state h3').filter(has_text='pendiente de conexi').count(), r
        assert 'NaN' not in page.locator('main').inner_text(),r
        if r in ['inicio','inflacion','agente']:page.screenshot(path=str(OUT/(r+'-desktop.png')),full_page=True)
    route('grupos');page.locator('.group-card').first.click();page.wait_for_timeout(400)
    expect(page.locator('.giant-amount')).to_be_visible();page.screenshot(path=str(OUT/'grupo-desktop.png'),full_page=True)
    results.append('12 API screens render without unavailable routes or NaN amounts')
    route('agente');page.locator('[data-action="agent-tab"][data-id="permisos"]').click();page.wait_for_timeout(350)
    expect(page.locator('input[name="topes_USDT"]')).to_have_value('300')
    page.screenshot(path=str(OUT/'permissions-desktop.png'),full_page=True)
    results.append('Permissions display supported server limits by currency')
    for width in [360,390,768,1440]:
        page.set_viewport_size({'width':width,'height':844})
        for r in ['inicio','agente','grupos','economia','captura','inflacion','configuracion']:
            route(r)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'),(width,r)
        if width==390:
            route('inicio');page.screenshot(path=str(OUT/'inicio-mobile.png'),full_page=True)
    results.append('Responsive layouts checked at 360, 390, 768 and 1440 pixels')
    assert not errors,errors
    assert not [c for c in calls if c['status']>=400],calls
    (OUT/'report.json').write_text(json.dumps({'results':results,'page_errors':errors,'network_errors':[c for c in calls if c['status']>=400],'transport':'Browser fetch bridged to real local HTTP; native CORS not tested.'},indent=2))
    print(json.dumps({'passed':len(results),'results':results,'errors':errors},indent=2))
    browser.close()
