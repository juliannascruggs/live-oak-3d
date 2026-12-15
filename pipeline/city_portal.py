"""Download verified public AB+C attachments through the ordinary browser UI."""
import asyncio
import re
import sys
from urllib.parse import urlparse

from playwright.async_api import async_playwright, TimeoutError as BrowserTimeout

HOST = 'abc.austintexas.gov'
SEARCH = f'https://{HOST}/citizenportal/app/public-search'
MAX_BYTES = 160 * 1024 * 1024


def result_count(text):
    match = re.search(r'(?m)^\s*(\d+) Results?\s*$', text)
    return int(match[1]) if match else None


async def _fetch(case, stage, rank):
    permit = case['permit_number']
    blocked = asyncio.Event()
    async with async_playwright() as p:
        browser = await p.chromium.launch(timeout=35_000)
        context = await browser.new_context(accept_downloads=True)
        page = await context.new_page()

        async def access_response(response):
            if urlparse(response.url).hostname == HOST:
                if response.status in (401, 403, 429):
                    blocked.set()
                elif response.request.is_navigation_request() and response.status == 200:
                    if 'Incapsula incident ID' in (await response.text())[:8192]:
                        blocked.set()

        page.on('response', access_response)

        def check_access():
            if blocked.is_set() or '/login' in urlparse(page.url).path:
                raise PermissionError('AB+C stopped public access; no retry attempted.')

        phase = 'search'
        try:
            print(f'AB+C: opening {permit}', file=sys.stderr, flush=True)
            await page.goto(SEARCH, wait_until='domcontentloaded', timeout=30_000)
            check_access()
            field = page.locator('#searchTerm_ID:visible')
            await field.wait_for(timeout=20_000)
            await asyncio.sleep(2)
            await field.press_sequentially(permit, delay=110, timeout=25_000)
            await page.get_by_role('button', name='Search', exact=True).click(timeout=15_000)
            details = page.locator('datatable-body-row').filter(has=page.get_by_text(permit, exact=True)).filter(
                has=page.get_by_text('Detail', exact=True))
            await details.first.wait_for(timeout=25_000)
            check_access()
            exact = []
            for row in await details.all():
                cells = row.locator('datatable-body-cell')
                if await cells.count() and (await cells.first.inner_text()).strip() == permit:
                    exact.append(row)
            if len(exact) != 1:
                return {'status': 'portal_case_not_verified', 'permit_number': permit}
            await exact[0].get_by_text('Detail', exact=True).click(timeout=15_000)
            phase = 'detail'
            await page.wait_for_url('**/folder-detail*', timeout=20_000)
            check_access()
            await page.get_by_text(permit, exact=True).first.wait_for(timeout=20_000)
            phase = 'attachments'
            await page.get_by_text('Folder Attachment', exact=True).first.click(timeout=20_000)
            actions = page.locator('button[title="Download"]:visible')
            inventory, files = [], []
            count = None
            for page_no in range(1, 13):
                check_access()
                await page.wait_for_function(r'''() => /(?:^|\n)File Name\s*\n/.test(document.body.innerText)
                    && /^\s*\d+ Results?\s*$/m.test(document.body.innerText)''', timeout=25_000)
                count = result_count(await page.locator('body').inner_text())
                if count:
                    await actions.first.wait_for(timeout=15_000)
                info = await actions.evaluate_all('''els => els.map(e => {
                    const row=e.closest('datatable-body-row');
                    if (!row) return null;
                    const cells=[...row.querySelectorAll('datatable-body-cell')].map(c=>c.innerText.trim());
                    return cells.length>=5 && cells[2] ? {description:cells[0], mime:cells[1], name:cells[2]} : null;
                })''')
                if None in info or (count and not info):
                    return {'status': 'portal_attachments_not_verified', 'reported_count': count}
                inventory.extend(info)
                for index, row in enumerate(info):
                    score = max(rank(row['description']), rank(row['name']))
                    if score < 100 or not row['name'].lower().endswith('.pdf'):
                        continue
                    check_access()
                    await asyncio.sleep(2)
                    async with page.expect_download(timeout=45_000) as pending:
                        await actions.nth(index).click(timeout=15_000)
                    download = await pending.value
                    original = await asyncio.wait_for(download.path(), timeout=90)
                    check_access()
                    if download.suggested_filename.casefold() != row['name'].casefold():
                        return {'status': 'portal_download_name_mismatch'}
                    size = original.stat().st_size
                    with original.open('rb') as stream:
                        if size > MAX_BYTES or stream.read(5) != b'%PDF-':
                            return {'status': 'portal_invalid_pdf'}
                    filename = f'attachment-{len(files)+1:02d}.pdf'
                    tmp = stage / f'.{filename}.tmp'
                    await download.save_as(tmp)
                    tmp.replace(stage / filename)
                    await download.delete()
                    files.append({**row, 'file': filename, 'rank': score, 'size_bytes': size})
                    print(f"AB+C: {permit} / {row['name']} ({size:,} bytes)", file=sys.stderr, flush=True)
                if count == len(inventory):
                    break
                next_page = page.get_by_role('button', name=str(page_no+1), exact=True).or_(
                    page.get_by_role('link', name=str(page_no+1), exact=True))
                if await next_page.count() != 1:
                    break
                await next_page.click(timeout=15_000)
                await page.get_by_text(info[0]['name'], exact=True).first.wait_for(state='hidden', timeout=20_000)
            check_access()
            if count != len(inventory):
                return {'status': 'portal_attachments_incomplete', 'reported_count': count}
            return {'status': 'downloaded' if files else 'no_plan_attachment', 'attachments': inventory,
                    'files': files, 'reported_count': count, 'inventory_complete': True}
        except (BrowserTimeout, TimeoutError, PermissionError) as exc:
            stopped = blocked.is_set() or '/login' in urlparse(page.url).path or isinstance(exc, PermissionError)
            return {'status': 'portal_blocked' if stopped else 'portal_timeout',
                    'phase': phase, 'message': str(exc)[:350]}
        finally:
            await browser.close()


def fetch_record_set(case, stage, rank):
    import time
    # A cold search can stall before any download. Back off and try once in
    # a fresh browser. Never retry access challenges or a partial download.
    for attempt in range(2):
        try:
            result = asyncio.run(_fetch(case, stage, rank))
        except BrowserTimeout:
            result = {'status': 'browser_launch_timeout'}
        retry = (result['status'] == 'browser_launch_timeout' or
                 result['status'] == 'portal_timeout' and result.get('phase') == 'search')
        if attempt or not retry:
            return result
        time.sleep(10)
