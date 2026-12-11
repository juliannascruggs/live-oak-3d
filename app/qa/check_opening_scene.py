"""Run just the R38 checks against the default editor (Playwright)."""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright
from opening_inventory import check


def main():
    handler = functools.partial(SimpleHTTPRequestHandler, directory=Path(__file__).resolve().parents[1])
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            page = browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/index.html?qa')
            page.locator('[data-ready="true"]').wait_for()
            result = check(page)
            browser.close()
    print(json.dumps(result, indent=2))
    return int(any(row['status']=='FAIL' for row in result.values()))


if __name__=='__main__':
    raise SystemExit(main())
