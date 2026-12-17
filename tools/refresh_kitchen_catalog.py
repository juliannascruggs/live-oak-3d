#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""Check DesignEase's public product listings without modifying catalog inputs."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
import json
import os
import re
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = 'research/kitchen-2027'
SOURCES = [f'{RESEARCH}/{name}.json' for name in (
    'trend-fronts', 'trend-island-materials', 'hardware-rules', 'trade-discounts',
)] + ['app/data/cabinet-catalog.json', 'app/data/cabinet-hardware.json']
SHOPIFY = {'www.semihandmade.com', 'semihandmade.com', 'moderntwig.com', 'www.moderntwig.com'}
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 DesignEaseCatalog/1.0')
MAX_BYTES = 6_000_000


def error(message):
    print(f'DesignEase catalog refresh could not finish: {message}. Check the run log before using the latest prices.')
    raise SystemExit(0)


def parts(url):
    p = urlsplit(url)
    if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password:
        raise ValueError('not a public HTTP(S) link')
    return p


def normalized(url, drop_variant=False):
    p = parts(url)
    query = p.query
    if drop_variant:
        query = '&'.join(q for q in query.split('&') if q.split('=', 1)[0] != 'variant')
    return urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip('/') or '/', query, ''))


def request_key(row):
    url = row['url']
    if not url:
        return None
    try:
        p = parts(url)
        shopify = p.hostname in SHOPIFY and re.fullmatch(r'/products/[^/]+/?', p.path)
        # Trailing slashes on non-Shopify URLs may carry server-side meaning.
        query = urlsplit(normalized(url, True)).query if shopify else p.query
        return urlunsplit((p.scheme, p.netloc, p.path.rstrip('/') if shopify else p.path, query, ''))
    except ValueError:
        return None


def catalog(root):
    rows = []

    def walk(obj, source, path=(), sku=None, description=None):
        if isinstance(obj, list):
            for i, v in enumerate(obj):
                walk(v, source, (*path, i), sku, description)
        if not isinstance(obj, dict):
            return
        sku = obj.get('sku', sku)
        description = next((obj[k] for k in ('desc', 'name', 'series', 'supplier')
                            if isinstance(obj.get(k), str)), description)
        price_key = next((k for k in ('usd', 'priceUsd') if k in obj), None)
        # Include unpriced entries too; a null value may be an intentional quote-only row.
        if price_key:
            url = obj.get('url')
            row = dict(source=source, path='/' + '/'.join(map(str, path)),
                       url=url, old=obj[price_key], sku=sku,
                       supplier_sku=obj.get('supplierSku') or (
                           (obj.get('offer') or {}).get('supplierSku')
                           if (obj.get('offer') or {}).get('url') == url else None),
                       variant=obj.get('variantId'), basis=obj.get('priceBasis'),
                       description=description)
            rows.append(row)
            for finish, price in sorted((obj.get('finishPricesUsd') or {}).items()):
                rows.append(dict(row, path=f"{row['path']}/finishPricesUsd/{finish}", old=price,
                                 description=f'{description} ({finish})', basis='configured_finish'))
        for key, value in obj.items():
            walk(value, source, (*path, key), sku, description)

    for source in SOURCES:
        document = json.loads((root / source).read_text(encoding='utf-8'))
        before = len(rows)
        walk(document, source)
        if source.endswith('trade-discounts.json'):
            if not document['programs']:
                raise ValueError(f'{source}: no trade programs')
        elif len(rows) == before:
            raise ValueError(f'{source}: no product rows found')
    return rows


@dataclass
class Response:
    url: str
    code: int | None = None
    text: str = ''
    reason: str = ''


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


class Fetcher:
    """One worker per origin. Never follow unreviewed cross-origin redirects."""

    def __init__(self, delay=2):
        self.delay = delay
        self.next_request = 0.0
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.robots = {}
        self.backoff = 0

    def raw(self, url):
        time.sleep(max(0, self.next_request - time.monotonic()))
        self.next_request = time.monotonic() + self.delay
        try:
            with self.opener.open(Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en-US'}),
                                  timeout=20) as r:
                data = r.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    return Response(url, r.status, reason='response too large')
                return Response(url, r.status, data.decode('utf-8', errors='replace'))
        except HTTPError as e:
            with e:
                if e.code in (403, 429):
                    self.backoff = e.code
                return Response(url, e.code, reason=(e.headers.get('Location', '') if
                                e.code in (301, 302, 303, 307, 308) else f'HTTP {e.code}'))
        except (URLError, TimeoutError, OSError, ValueError) as e:
            return Response(url, reason=f'request failed ({type(e).__name__})')

    def get(self, url):
        current = url
        for _ in range(5):
            p = parts(current)
            origin = f'{p.scheme}://{p.netloc}'
            if self.backoff:
                return Response(current, reason=f'host paused after HTTP {self.backoff}')
            if origin not in self.robots:
                r = self.raw(origin + '/robots.txt')
                rp = RobotFileParser()
                if r.code == 200 and not r.reason and '<html' not in r.text.lower():
                    rp.parse(r.text.splitlines())
                    self.delay = max(self.delay, float(rp.crawl_delay('DesignEaseCatalog') or 0))
                elif r.code in (404, 410):
                    rp.parse(['User-agent: *', 'Disallow:'])
                else:
                    self.robots[origin] = f'robots.txt unavailable ({r.code or r.reason})'
                self.robots.setdefault(origin, rp)
            policy = self.robots[origin]
            if isinstance(policy, str):
                return Response(current, reason=policy)
            if not policy.can_fetch('DesignEaseCatalog', current):
                return Response(current, reason='disallowed by robots.txt')
            r = self.raw(current)
            if r.code not in (301, 302, 303, 307, 308) or not r.reason:
                return r
            target = urljoin(current, r.reason)
            try:
                target_parts = parts(target)
            except ValueError:
                return Response(current, r.code, reason='invalid redirect target')
            if target_parts.hostname != p.hostname or (p.scheme == 'https' and target_parts.scheme != 'https'):
                return Response(target, r.code, reason='cross-host or insecure redirect; review destination')
            current = target
        return Response(current, reason='redirect limit exceeded')


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.ld = []
        self.meta = defaultdict(set)
        self.active = False
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'script' and (a.get('type') or '').lower() == 'application/ld+json':
            self.active = True
        if tag == 'meta' and a.get('content'):
            self.meta[a.get('property') or a.get('name')].add(a['content'])

    def handle_endtag(self, tag):
        if tag == 'script':
            self.active = False

    def handle_data(self, data):
        if self.active:
            try:
                self.ld.append(json.loads(data, strict=False))
            except ValueError:
                pass


def objects(obj):
    if isinstance(obj, list):
        for x in obj:
            yield from objects(x)
    elif isinstance(obj, dict):
        yield obj
        for key in ('@graph', 'mainEntity', 'hasVariant'):
            yield from objects(obj.get(key))


def kind(obj, name):
    names = obj.get('@type') or []
    return any(str(n).rsplit('/', 1)[-1] == name for n in as_list(names))


def as_list(obj):
    return obj if isinstance(obj, list) else [obj]


def identifier(value):
    s = str(value or '').strip().upper()
    if re.fullmatch(r'\d{3}\.\d{3}\.\d{2}', s):
        return s.replace('.', '')  # IKEA article formatting only
    return s


def money(value):
    if not re.fullmatch(r'\d+(?:\.\d+)?', str(value)):
        return None
    try:
        p = Decimal(str(value))
        return p if 0 < p < 1_000_000_000 and p == p.quantize(Decimal('.01')) else None
    except InvalidOperation:
        return None


@dataclass
class Listing:
    page: Response
    products: list
    meta: dict
    shop: Response | None = None
    variants: list | None = None
    usd: bool = False


def inspect(fetcher, url):
    r = fetcher.get(url)
    if r.code != 200 or r.reason:
        return Listing(r, [], {})
    if re.search(r'<title[^>]*>\s*(access denied|just a moment|robot check|attention required|page not found|404\b)', r.text, re.I):
        r.reason = 'block page or soft 404; review manually'
        return Listing(r, [], {})
    page = Page(r.text)
    products = [p for p in objects(page.ld) if kind(p, 'Product')]
    listing = Listing(r, products, page.meta)
    p = parts(r.url)
    if p.hostname in SHOPIFY and re.fullmatch(r'/products/[^/]+/?', p.path):
        currencies = set(re.findall(r'Shopify\.currency\s*=\s*\{\s*"active"\s*:\s*"([A-Z]{3})"', r.text))
        listing.usd = currencies == {'USD'}
        endpoint = urlunsplit((p.scheme, p.netloc, p.path.rstrip('/') + '.js', p.query, ''))
        shop = fetcher.get(endpoint)
        listing.shop = shop
        if shop.code == 200 and not shop.reason:
            try:
                data = json.loads(shop.text)
                if data.get('handle') == p.path.rstrip('/').rsplit('/', 1)[-1] and isinstance(data.get('variants'), list):
                    listing.variants = [v for v in data['variants'] if isinstance(v, dict)]
            except (ValueError, AttributeError):
                pass
    return listing


def extract_price(row, listing):
    url = row['url']
    variant = row.get('variant')
    if not variant:
        variant = (parse_qs(parts(url).query).get('variant') or [None])[0]
    sku = identifier(row.get('sku'))
    if variant:
        if listing.variants is None:
            return None, None, 'variant data unavailable'
        matches = [v for v in listing.variants if str(v.get('id')) == str(variant)]
        if not matches:
            return None, None, 'exact variant no longer listed'
        if (len(matches) == 1 and sku and identifier(matches[0].get('sku')) == sku
                and listing.usd and type(matches[0].get('price')) is int):
            p = money(Decimal(matches[0]['price']) / 100)
            if p is not None:
                return p, 'Shopify .js variant; USD from product page', ''
        return None, None, 'variant SKU, currency or price unverified'

    host = parts(url).hostname
    if row.get('basis') not in (None, 'listed_unit', 'listed_frame') and not (
            row.get('basis') == 'listed_size_selector' and host == 'www.ikea.com'):
        return None, None, 'manual check for exact size, configuration or quote'
    if host == 'www.ikea.com' and not parts(listing.page.url).path.startswith('/us/en/p/'):
        return None, None, 'not a US IKEA product page'
    supplier = identifier(row.get('supplier_sku'))
    matches = [p for p in listing.products if
               (sku and sku in {identifier(p.get('sku')), identifier(p.get('mpn'))})
               or (supplier and supplier in {identifier(p.get('sku')), identifier(p.get('productID'))})]
    if len(matches) != 1:
        return None, None, 'no unique structured product matching exact SKU'
    product = matches[0]
    offers = as_list(product.get('offers'))
    # Never choose a default or cheapest offer from a range or multiple sellers.
    if product.get('hasVariant') or len(offers) != 1:
        return None, None, 'multiple variant or seller offers'
    offer = offers[0]
    if isinstance(offer, dict):
        if (not kind(offer, 'Offer') or offer.get('priceCurrency') != 'USD'
                or offer.get('eligibleQuantity') or offer.get('priceSpecification')):
            return None, None, 'not a single explicit USD order price'
        p = money(offer.get('price'))
        if p is not None:
            return p, 'JSON-LD exact SKU Offer', ''
    elif host != 'www.ikea.com' and len(listing.products) == 1:
        amounts = listing.meta.get('product:price:amount', set()) | listing.meta.get('og:price:amount', set())
        currencies = listing.meta.get('product:price:currency', set()) | listing.meta.get('og:price:currency', set())
        if len(amounts) == 1 and currencies == {'USD'} and (p := money(next(iter(amounts)))) is not None:
            return p, 'Open Graph price on exact SKU product page', ''
    return None, None, 'no verifiable exact-item USD price'


def observe(row, listing):
    result = dict(row, new=None, status='unreadable', http_status=None,
                  final_url=None, url_status='unchecked', reason='missing or invalid product URL', evidence=None)
    if listing is None:
        return result
    r = listing.page
    result.update(http_status=r.code, final_url=r.url, reason=r.reason)
    if r.code in (404, 410):
        return dict(result, status='dead', url_status='dead')
    if r.code in (301, 302, 303, 307, 308):
        return dict(result, url_status='redirect_unverified')
    if r.code != 200 or r.reason:
        return result
    key = request_key(row)
    again = normalized(r.url) != normalized(key or row['url'])
    result['url_status'] = 'redirected' if again else 'reachable'
    value, method, reason = extract_price(row, listing)
    if value is None:
        if reason == 'exact variant no longer listed':
            result['url_status'] = 'variant_missing'
        return dict(result, reason=reason)
    if not again:
        result['final_url'] = row['url']  # keep the exact variant link, not the grouped fetch URL
    return dict(result, new=float(value), status='ok' if money(row['old']) == value else 'changed',
                reason='', evidence={'method': method, 'url': listing.shop.url if method.startswith('Shopify') and listing.shop else r.url})


def scan(rows):
    batches = defaultdict(lambda: defaultdict(list))
    result = [None] * len(rows)
    for i, row in enumerate(rows):
        key = request_key(row)
        if key:
            batches[parts(key).hostname][key].append(i)
        else:
            result[i] = observe(row, None)

    def host_scan(group):
        fetcher = Fetcher()
        for url, indices in group.items():
            listing = inspect(fetcher, url)
            for i in indices:
                result[i] = observe(rows[i], listing)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(host_scan, sorted(batches.values(), key=len, reverse=True)))
    return result


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
            f.write('\n')
            f.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--limit', type=int, help='sample this many distinct product requests; never write live copy')
    parser.add_argument('--output', type=Path, help='override output directory (required for samples)')
    parser.add_argument('--quiet-if-unchanged', action='store_true')
    args = parser.parse_args(['--help'] if sys.argv[1:] == ['help'] else None)
    if args.limit is not None and (args.limit < 1 or args.output is None):
        parser.error('--limit requires a positive count and --output for the sample report')
    try:
        all_rows = catalog(args.root)
        rows = all_rows
        if args.limit is not None:
            # Pick one row per distinct request; cycle hosts so samples exercise different retailers.
            groups = defaultdict(dict)
            for row in rows:
                key = request_key(row)
                if key:
                    groups[parts(key).hostname].setdefault(key, row)
            queues = [iter(group.values()) for group in groups.values()]
            rows = []
            while queues and len(rows) < args.limit:
                for queue in queues[:]:
                    if (row := next(queue, None)) is None:
                        queues.remove(queue)
                    else:
                        rows.append(row)
                    if len(rows) == args.limit:
                        break
        output = args.output or args.root / RESEARCH
        when = datetime.now(ZoneInfo('America/Chicago'))
        day = when.date().isoformat()
        path = output / 'refresh' / f'{day}.json'
        results = scan(rows)
        counts = Counter(r['status'] for r in results)
        links = Counter(r['url_status'] for r in results)
        atomic_json(path, {'checked_at': when.isoformat(), 'sample': args.limit is not None,
                           'records_examined': len(results), 'catalog_records': len(all_rows),
                           'distinct_requests': len({key for r in rows if (key := request_key(r))}),
                           'counts': dict(counts), 'links': dict(links), 'rows': results})
        if args.limit is None:
            atomic_json(output / 'live-prices.json', {'checked_at': when.isoformat(), 'report': path.name,
                        'rows': [dict(r, price=r['new'], seenLive=day if r['new'] is not None else None)
                                 for r in results]})
        if (not args.quiet_if_unchanged or counts['changed'] or counts['dead']
                or links['redirected'] or links['redirect_unverified'] or links['variant_missing']):
            print(f"DesignEase: {len(results)} catalog price entries checked, {counts['changed']} prices changed "
                  f"from the catalog, {counts['dead']} entries had pages gone, "
                  f"{links['redirected'] + links['redirect_unverified']} redirected, "
                  f"{links['variant_missing']} variants missing, and "
                  f"{counts['unreadable']} prices couldn’t be verified. Original catalog prices were left unchanged.")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        error(str(exc))


if __name__ == '__main__':
    main()
