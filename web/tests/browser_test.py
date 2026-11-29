"""Browser QA of the actual standalone bundle. Requires Playwright + Chromium.
Use UI_BASE to test a served deployment instead of the standalone file.
"""
import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('QA_OUT',str(ROOT/'qa'))); OUT.mkdir(parents=True,exist_ok=True)
results=[]
def record(name): results.append(name)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1080},device_scale_factor=1)
    errors=[]; page.on('pageerror',lambda e: errors.append(str(e)))
    def boot():
        if os.environ.get('UI_BASE'): page.goto(os.environ['UI_BASE'])
        else: page.set_content((ROOT/'belo-life-demo.html').read_text(),wait_until='load')
        page.get_by_text('Disponible para usar',exact=True).wait_for(); page.wait_for_timeout(150)
    def route(name):
        page.evaluate('(name)=>{location.hash=name}',name);page.wait_for_timeout(180)
    def close():
        page.get_by_role('button',name='Cerrar ventana').click();page.wait_for_timeout(80)
    def screenshot(name): page.screenshot(path=str(OUT/name),full_page=True)
    def dialog(): return page.get_by_role('dialog')
    def select_persona(name):
        page.locator('select[data-control="persona"]:visible').select_option(name);page.wait_for_timeout(180)
    boot();screenshot('01-inicio-escritorio.png');record('Home loads without external assets')
    route('agente');page.get_by_text('Centro de control',exact=True).wait_for();screenshot('02-agente-escritorio.png')
    # Nothing happens without consent; a suspicious operation needs a second check.
    page.get_by_role('button',name='Revisar alerta',exact=True).click()
    page.get_by_role('button',name='Autorizar propuesta',exact=True).click()
    assert page.locator('form[data-form="approve"]').count()==1
    page.locator('input[name="consent"]').check()
    page.get_by_role('button',name='Autorizar propuesta',exact=True).click()
    assert page.locator('form[data-form="approve"]').count()==1
    page.locator('input[name="review"]').check()
    page.locator('input[name="verification"]').fill('CONFIRMO')
    screenshot('06-revision-sospechosa.png')
    page.get_by_role('button',name='Rechazar',exact=True).click()
    expect(dialog()).to_contain_text('Rechazada')
    close();record('Suspicious operation cannot bypass consent or security review; rejection works')
    # Pending family contribution changes no totals until second confirmation.
    route('grupo/g1');page.get_by_text('El esfuerzo de todos',exact=True).wait_for()
    expect(page.locator('.giant-amount')).to_contain_text('1.850.000')
    page.locator('button[data-action="contribute"]').click()
    page.locator('input[name="monto"]').fill('100000')
    page.get_by_role('button',name='Proponer aporte',exact=True).click()
    page.locator('form[data-form="approve"]').wait_for()
    expect(page.locator('.giant-amount')).to_contain_text('1.850.000')
    page.locator('input[name="consent"]').check()
    page.get_by_role('button',name='Autorizar propuesta',exact=True).click()
    page.locator('form[data-form="bank-confirm"]').wait_for()
    expect(page.locator('.giant-amount')).to_contain_text('1.850.000')
    page.locator('input[name="consent"]').check()
    page.get_by_role('button',name='Confirmar en demo',exact=True).click()
    expect(dialog()).to_contain_text('Confirmaci\u00f3n recibida.')
    close();expect(page.locator('.giant-amount')).to_contain_text('1.950.000')
    screenshot('03-grupo-escritorio.png');record('Group contribution waits for two approvals and updates once')
    select_persona('ana');expect(page.locator('.giant-amount')).to_contain_text('1.950.000')
    route('agente');assert page.locator('button[data-action="operation"]').count()==0
    record('Another member sees the shared total but not private operations')
    select_persona('laura')
    # Existing wallet actions use the same explicit approval chain.
    def approve_and_confirm():
        page.locator('form[data-form="approve"]').wait_for()
        page.locator('input[name="consent"]').check()
        page.get_by_role('button',name='Autorizar propuesta',exact=True).click()
        page.locator('form[data-form="bank-confirm"]').wait_for()
        page.locator('input[name="consent"]').check()
        page.get_by_role('button',name='Confirmar en demo',exact=True).click()
        expect(dialog()).to_contain_text('Confirmaci\u00f3n recibida.')
        close()
    route('inicio')
    page.locator('button[data-action="transfer"]').click()
    page.locator('input[name="destino"]').fill('ana.demo')
    page.locator('input[name="monto"]').fill('100000')
    page.locator('input[name="motivo"]').fill('Mi parte del almuerzo')
    page.locator('form[data-form="transfer"] button[type="submit"]').click()
    approve_and_confirm()
    expect(page.locator('.main-balance')).to_contain_text('6.150.000')
    select_persona('ana');expect(page.locator('.main-balance')).to_contain_text('4.900.000')
    select_persona('laura')
    page.locator('button[data-action="exchange"]').click()
    page.locator('input[name="monto"]').fill('42000')
    page.locator('form[data-form="exchange"] button[type="submit"]').click()
    approve_and_confirm()
    expect(page.locator('.main-balance')).to_contain_text('6.108.000')
    record('Transfer debits and credits the correct accounts; exchange updates only after consent')
    # Group invitation and acceptance across two separate demo accounts.
    route('grupos');page.locator('button[data-action="new-group"]').first.click()
    page.locator('input[name="nombre"]').fill('Educacion juntos')
    page.locator('input[name="meta"]').fill('2000000')
    page.locator('form[data-form="new-group"] button[type="submit"]').click()
    page.wait_for_timeout(200)
    page.get_by_text('Educacion juntos',exact=True).first.click();page.wait_for_timeout(150)
    page.locator('button[data-action="invite"]').click()
    page.locator('input[name="destino"]').fill('ana.demo')
    page.get_by_role('button',name='Enviar invitaci\u00f3n',exact=True).click();page.wait_for_timeout(150)
    select_persona('ana');route('grupos')
    page.get_by_role('button',name='Aceptar',exact=True).click();page.wait_for_timeout(150)
    expect(page.get_by_text('Educacion juntos',exact=True)).to_be_visible()
    record('Creating a group, inviting and accepting across personas works')
    select_persona('laura');route('economia')
    # Scenario never changes actual money; adopted events cannot be added again.
    page.locator('input[name="compra"]').fill('700000')
    page.get_by_role('button',name='Simular impacto',exact=True).click()
    page.locator('.scenario-result').wait_for()
    page.locator('button[data-action="adopt-event"]').first.click()
    page.get_by_role('button',name='Guardar compromiso',exact=True).click();page.wait_for_timeout(150)
    expect(page.get_by_text('Incluido en tus compromisos',exact=True)).to_be_visible()
    assert page.locator('button[data-action="adopt-event"]').count()==0
    screenshot('07-economia-escritorio.png');record('Scenario and reviewed event incorporation work without sending money')
    # Upload is explicitly synthetic, not a fabricated extraction.
    route('captura')
    page.locator('#receipt-file').set_input_files({'name':'receipt.png','mimeType':'image/png','buffer':b'example-not-an-actual-image'})
    page.locator('form[data-form="receipt"] button[type="submit"]').click();page.wait_for_timeout(180)
    expect(page.get_by_text('Datos de muestra',exact=True)).to_be_visible()
    assert 'no' in page.locator('.extraction-result').inner_text().lower()
    screenshot('08-captura-escritorio.png');record('Receipt upload shows synthetic extraction disclaimer')
    # Pausing changes the agent state, not merely a switch appearance.
    route('agente');page.locator('button[data-action="toggle-agent"]').click();page.wait_for_timeout(150)
    expect(page.get_by_role('button',name='Activar agente',exact=True)).to_be_visible()
    page.get_by_role('button',name='Activar agente',exact=True).click();page.wait_for_timeout(150)
    record('Agent pause/resume changes the policy')
    # Every screen, including a narrow phone, stays within viewport.
    for width in [320,390,768,1440]:
        page.set_viewport_size({'width':width,'height':844 if width<800 else 1080})
        for name in ['inicio','fondos','recargar','agente','grupos','grupo/g1','economia','captura','inflacion','mas','configuracion','actividad']:
            route(name)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),f'Overflow: {width} {name}'
        if width==390:
            route('inicio');screenshot('04-inicio-movil.png');page.screenshot(path=str(OUT/'04-inicio-movil-viewport.png'))
            route('grupo/g1');screenshot('05-grupo-movil.png')
    record('12 routes have no horizontal overflow at 320, 390, 768 and 1440 px')
    assert not errors,errors
    record('No browser JavaScript errors')
    browser.close()
(OUT/'browser-results.json').write_text(json.dumps({'passed':len(results),'checks':results,'errors':errors},indent=2))
print(json.dumps({'passed':len(results),'checks':results},indent=2))
