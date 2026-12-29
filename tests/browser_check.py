"""Real Chromium desktop/mobile smoke tests against generated files, no live job-site navigation."""
import json, threading
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
def run():
 feed=json.loads((ROOT/'docs/data/jobs.json').read_text())
 active=[j for j in feed['jobs'] if j['active'] and not j.get('duplicate_of')]
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT/'docs')))
 threading.Thread(target=server.serve_forever,daemon=True).start()
 url=f'http://127.0.0.1:{server.server_port}/'
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch()
   for width,height in [(1440,1000),(390,844)]:
    context=browser.new_context(viewport={'width':width,'height':height})
    page=context.new_page();errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(url) else route.abort())
    page.goto(url,wait_until='domcontentloaded')
    expect(page.locator('#canada-total')).to_have_text(f'{len(active):,}')
    page.locator('#region').select_option('all')
    expect(page.locator('#result')).to_have_text(f'{len(active)} matching jobs')
    expect(page.locator('#jobs article')).to_have_count(min(36,len(active)))
    if len(active)>36:
     page.locator('#next-page').click();expect(page.locator('#page-label')).to_contain_text('Page 2')
     page.locator('#prev-page').click();expect(page.locator('#page-label')).to_contain_text('Page 1')
    page.locator('#query').fill('zz-no-matching-job-zz')
    expect(page.locator('#result')).to_have_text('0 matching jobs')
    page.locator('#reset-filters').click()
    expect(page.locator('#result')).to_have_text(f'{len(active)} matching jobs')
    if active:
     page.locator('#jobs article select').first.select_option('Saved')
     page.locator('#tracking').select_option('Saved')
     expect(page.locator('#result')).to_have_text('1 matching jobs')
     page.reload(wait_until='domcontentloaded');expect(page.locator('#canada-total')).to_have_text(f'{len(active):,}')
     page.locator('#region').select_option('all')
     page.locator('#tracking').select_option('Saved')
     expect(page.locator('#result')).to_have_text('1 matching jobs')
    aged=[j for j in feed['jobs'] if not j['active'] and j.get('freshness')=='needs_verification' and not j.get('duplicate_of')]
    if aged:
     page.locator('#tracking').select_option('')
     page.locator('#freshness-filter').select_option('needs_verification')
     expect(page.locator('#result')).to_have_text(f'{len(aged)} matching jobs')
     expect(page.locator('#jobs article').first).to_contain_text('Needs verification')
     expect(page.locator('#canada-total')).to_have_text(f'{len(active):,}')
     page.locator('#jobs article select').first.select_option('Applied')
     page.locator('#freshness-filter').select_option('')
     page.locator('#tracking').select_option('Applied')
     expect(page.locator('#result')).to_have_text('1 matching jobs')
     expect(page.locator('#jobs article').first).to_contain_text('Needs verification')
    # Network failure must retain a valid inventory.
    page.route('**/data/jobs.json?*',lambda route:route.abort())
    page.locator('#refresh-jobs').click()
    expect(page.locator('#status')).to_contain_text('Showing last valid collection')
    expect(page.locator('#canada-total')).to_have_text(f'{len(active):,}')
    assert not errors,errors
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 4'),f'Horizontal page overflow at {width}px'
    context.close()
   browser.close()
 finally:server.shutdown();server.server_close()
 print('Chromium desktop and mobile end-to-end checks passed.')
if __name__=='__main__':run()
