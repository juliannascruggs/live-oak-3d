"""Public AB+C Folder Attachment adapter, based on the existing abc_portal.py flow."""
import asyncio
import base64
import re
import sys
from urllib.parse import urlparse

from curl_cffi import requests
from playwright.async_api import async_playwright, TimeoutError as BrowserTimeout

HOST = 'abc.austintexas.gov'
SEARCH = f'https://{HOST}/citizenportal/app/public-search'
MAX_BYTES = 160 * 1024 * 1024


async def _fetch(case, stage, rank):
    permit = case['permit_number']
    blocked = asyncio.Event()
    payload = asyncio.Queue()
    capture = False
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        context = await browser.new_context(accept_downloads=True)
        page = await context.new_page()
        client = requests.Session(impersonate='chrome124')

        async def route_request(route):
            req = route.request
            parsed = urlparse(req.url)
            if parsed.scheme != 'https' or parsed.hostname != HOST:
                await route.abort()
                return
            headers = {k: v for k, v in req.headers.items() if k not in ('host', 'content-length')}
            try:
                res = await asyncio.to_thread(client.request, req.method, req.url, headers=headers,
                                              data=req.post_data_buffer, timeout=55, allow_redirects=False)
            except requests.RequestsError:
                await route.abort()
                return
            body = res.content
            if (res.status_code in (403, 429) and req.is_navigation_request()) or (
                    len(body) < 8192 and b'Incapsula incident ID' in body):
                blocked.set()
            if capture and 'attachment' in parsed.path.lower() and res.ok:
                if not body.startswith(b'%PDF-') and 'json' in res.headers.get('content-type', ''):
                    try:
                        body_pdf = base64.b64decode(res.json()['content'], validate=True)
                    except (ValueError, KeyError, TypeError):
                        body_pdf = b''
                else:
                    body_pdf = body
                if body_pdf.startswith(b'%PDF-') and len(body_pdf) <= MAX_BYTES:
                    payload.put_nowait(body_pdf)
            response_headers = {k: v for k, v in res.headers.items()
                                if k not in ('content-encoding', 'content-length', 'transfer-encoding', 'set-cookie')}
            await route.fulfill(status=res.status_code, headers=response_headers, body=body)

        def check_access():
            if blocked.is_set() or '/login' in urlparse(page.url).path:
                raise PermissionError('AB+C stopped public access; no retry attempted.')

        await context.route('**/*', route_request)
        try:
            print(f'AB+C: opening {permit}', file=sys.stderr, flush=True)
            await page.goto(SEARCH, wait_until='domcontentloaded', timeout=60_000)
            check_access()
            field = page.locator('#searchTerm_ID:visible, input[type=text]:visible').first
            await field.fill(permit, timeout=45_000)
            await page.get_by_role('button', name='Search', exact=True).click(timeout=30_000)
            details = page.get_by_text('Detail', exact=True)
            await details.first.wait_for(timeout=45_000)
            check_access()
            rows = await details.evaluate_all('''els => els.map(e => {
                const tr = e.closest('tr');
                if (tr) return tr.querySelector('td')?.innerText.trim() || '';
                for (let row=e.parentElement; row && row!==document.body; row=row.parentElement) {
                    const lines=row.innerText.trim().split(/\\n+/).map(s=>s.trim()).filter(Boolean);
                    if (lines.at(-1)==='Detail' && lines.filter(s=>s==='Detail').length===1
                        && /^\\d{4}-\\d+ [A-Z]+$/.test(lines[0])) return lines[0];
                }
                return '';
            })''')
            matches = [i for i, value in enumerate(rows) if value == permit]
            if not matches:
                # Known div grid: action cell is last in consecutive rows.
                body = (await page.locator('body').inner_text()).split('Actions', 1)[-1]
                columns = re.split(r'\n\s*Detail\s*\n', '\n' + body + '\n')[:-1]
                if len(columns) == len(rows):
                    matches = [i for i, col in enumerate(columns) if col.strip().split('\n')[0].strip() == permit]
            if len(matches) != 1:
                return {'status': 'portal_case_not_verified', 'permit_number': permit}
            await details.nth(matches[0]).click(timeout=20_000)
            await page.wait_for_url('**/folder-detail*', timeout=40_000)
            check_access()
            await page.get_by_text(permit, exact=True).first.wait_for(timeout=30_000)
            await page.get_by_text('Folder Attachment', exact=True).first.click(timeout=30_000)
            actions = page.locator('button, a').filter(has_text=re.compile(r'^\s*Download\s*$', re.I))
            inventory = []
            files = []
            count = None
            # Allow for the async table's initial empty state, then paginate serially.
            for _ in range(12):
                check_access()
                await page.wait_for_function('''() => /\\b\\d+ Results\\b|No (?:attachments|records|results)/i.test(document.body.innerText)''', timeout=40_000)
                text = await page.locator('body').inner_text()
                total = re.search(r'\b(\d+) Results\b', text)
                count = int(total[1]) if total else 0
                info = await actions.evaluate_all('''els => els.map(e => {
                    for (let row=e.parentElement; row && row!==document.body; row=row.parentElement) {
                        const lines=row.innerText.trim().split(/\\n+/).map(s=>s.trim()).filter(Boolean);
                        const idx=lines.findIndex(s=>/^(?:application|image|text)\\//i.test(s));
                        if(idx>=0 && lines[idx+1] && lines.filter(s=>s==='Download').length===1)
                            return {description:lines.slice(0,idx).join(' '),mime:lines[idx],name:lines[idx+1]};
                    }
                    return null;
                })''')
                if len(info) != len([r for r in info if r]) or (count and not info):
                    return {'status': 'portal_attachments_not_verified', 'reported_count': count}
                inventory.extend(info)
                candidates = [(i, row, max(rank(row['description']), rank(row['name'])))
                              for i, row in enumerate(info) if row['mime'] == 'application/pdf' or row['name'].lower().endswith('.pdf')]
                # A stamped revision can be only changed sheets. Keep the base set and named revisions.
                for index, row, score in sorted(candidates, key=lambda r: -r[2]):
                    if not score or (score < 100 and any(f['rank'] >= 100 for f in files)):
                        continue
                    check_access()
                    capture = True
                    await actions.nth(index).click(timeout=20_000)
                    try:
                        pdf = await asyncio.wait_for(payload.get(), timeout=55)
                    except TimeoutError:
                        check_access()
                        return {'status': 'portal_download_failed', 'attachments': inventory, 'failed_file': row['name']}
                    finally:
                        capture = False
                    check_access()
                    filename = f'attachment-{len(files)+1:02d}.pdf'
                    temp = stage / f'.{filename}.tmp'
                    temp.write_bytes(pdf)
                    temp.replace(stage / filename)
                    files.append({**row, 'file': filename, 'rank': score, 'size_bytes': len(pdf)})
                    print(f"AB+C: {permit} / {row['name']} ({len(pdf):,} bytes)", file=sys.stderr, flush=True)
                if count <= len(inventory):
                    break
                page_no = len(inventory) // 10 + 1
                # Angular grid uses numbered buttons/links. Never silently skip another results page.
                next_page = page.get_by_role('button', name=str(page_no), exact=True).or_(page.get_by_role('link', name=str(page_no), exact=True))
                if await next_page.count() != 1:
                    break
                first = info[0]['name']
                await next_page.click(timeout=15_000)
                await page.get_by_text(first, exact=True).first.wait_for(state='hidden', timeout=30_000)
            check_access()
            if not files:
                return {'status': 'no_plan_attachment' if count == len(inventory) else 'portal_attachments_incomplete',
                        'attachments': inventory, 'reported_count': count}
            return {'status': 'downloaded', 'attachments': inventory, 'files': files, 'reported_count': count,
                    'inventory_complete': count == len(inventory)}
        except (BrowserTimeout, PermissionError) as exc:
            stopped = blocked.is_set() or '/login' in urlparse(page.url).path or isinstance(exc, PermissionError)
            return {'status': 'portal_blocked' if stopped else 'portal_timeout', 'message': str(exc)[:350]}
        finally:
            await browser.close()
            client.close()


def fetch_record_set(case, stage, rank):
    return asyncio.run(_fetch(case, stage, rank))
