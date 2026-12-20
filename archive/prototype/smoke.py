from playwright.sync_api import sync_playwright
from pathlib import Path
import shutil
with sync_playwright() as p:
 b=p.chromium.launch()
 page=b.new_page()
 errors=[]
 page.on('pageerror',lambda e: errors.append(str(e)))
 page.goto(Path(__file__).with_name('index.html').resolve().as_uri())
 for w in [1440,390]:
  page.set_viewport_size(dict(width=w,height=900))
  page.evaluate('reset()')
  for _ in range(2): page.get_by_text('Simulate review').click()
  assert page.evaluate('q[1].b')==2
  page.get_by_text('Review selected now').click()
  assert page.evaluate('events.length')==3
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  page.get_by_text('Queue simulator').click()
  assert page.locator('.num').all_text_contents()==['3 min','15 min','9 min']
  for c in range(5):
   page.select_option('select',str(c))
   assert page.evaluate('replay(cap).every(x=>x.b<=cap)')
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
 assert not errors,errors
 print('PASS desktop and mobile')
