from playwright.sync_api import sync_playwright
import subprocess,time,os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
server=subprocess.Popen(['python','-m','http.server','8790','--bind','127.0.0.1','--directory',str(root/'frontend'/'dist')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
 time.sleep(1)
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox'])
  page=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
  errors=[]
  page.on('pageerror',lambda error:errors.append(str(error)))
  page.goto('http://127.0.0.1:8790/')
  page.get_by_role('button',name='Try safely').click()
  page.get_by_role('button',name='Record money',exact=False).click()
  page.get_by_role('button',name='Cash sale').click()
  for n in ['5','0','0']: page.get_by_role('button',name=n,exact=True).click()
  page.get_by_role('button',name='Next',exact=False).click()
  page.get_by_role('button',name='Skip').click()
  page.get_by_role('heading',name='Check before saving').wait_for()
  assert '500' in page.locator('.review-row').inner_text()
  page.get_by_role('button',name='Save',exact=False).click()
  page.get_by_role('heading',name='Recorded').first.wait_for()
  page.get_by_role('button',name='My money',exact=False).click()
  page.get_by_role('heading',name='My money').wait_for()
  assert page.locator('.money-number').is_visible()
  page.get_by_role('button',name='Home',exact=True).click()
  page.get_by_role('combobox',name='Language').select_option('te-IN')
  page.get_by_role('button',name='డబ్బు నమోదు',exact=False).wait_for()
  assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
  page.screenshot(path='/tmp/paisa_mobile.png',full_page=True)
  page.get_by_role('combobox',name='Language').select_option('en-IN')
  page.get_by_role('button',name='More tools',exact=False).click()
  page.wait_for_timeout(500)
  assert not errors,errors
  print('PASS: 390px onboarding, sample manual cash sale, keypad, confirmation, totals, Telugu UI, no horizontal overflow, advanced navigation, no JS errors')
  browser.close()
finally:server.terminate()
