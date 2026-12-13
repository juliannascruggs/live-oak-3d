#!/usr/bin/env python3
"""Prepare product-page metadata for the static editor (run locally on trusted links).

Usage: python3 pipeline/product_fetch.py URL [--html saved-page.html]
"""
import argparse
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

LIMIT = 4_000_000
UNIT = r'''inches|inch|in\.?|["″]|mm|cm|ft|feet|['′]'''
NUM = r'(\d+(?:\.\d+)?)'


def web_url(value, base=''):
    if not isinstance(value, str) or not value.strip():
        return None
    url = urljoin(base, value)
    parts = urlsplit(url)
    if parts.scheme in ('http', 'https') and parts.hostname and not parts.username and not parts.password:
        return url
    return None


class ProductHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self.ld, self.text = {}, [], []
        self.script = None
        self.style = False
        self.title = ''
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == 'meta':
            self.meta[attr.get('property')] = attr.get('content')
        elif tag == 'script':
            self.script = attr.get('type', '')
        elif tag == 'style':
            self.style = True
        elif tag == 'title':
            self.in_title = True
        elif tag in ('tr', 'td', 'th', 'dt', 'dd', 'br', 'p'):
            self.text.append(' ')

    def handle_endtag(self, tag):
        if tag == 'script':
            self.script = None
        elif tag == 'style':
            self.style = False
        elif tag == 'title':
            self.in_title = False
        elif tag in ('tr', 'dd', 'p'):
            self.text.append('\n')

    def handle_data(self, data):
        if self.script == 'application/ld+json':
            try:
                self.ld.append(json.loads(data))
            except ValueError:
                pass
        elif self.script is None and not self.style:
            self.text.append(data)
            if self.in_title:
                self.title += data


def products(x):
    if isinstance(x, list):
        for child in x:
            yield from products(child)
    elif isinstance(x, dict):
        kinds = x.get('@type', [])
        if isinstance(kinds, str):
            kinds = [kinds]
        if isinstance(kinds, list) and any(str(k).split('/')[-1] == 'Product' for k in kinds):
            yield x
        for child in x.values():
            yield from products(child)


def to_inches(value, unit):
    unit = unit.lower()
    factor = {'cm': 1/2.54, 'cmt': 1/2.54, 'mm': 1/25.4, 'mmt': 1/25.4,
              'ft': 12, 'feet': 12, 'fot': 12, "'": 12, '′': 12}.get(unit, 1)
    return round(float(value) * factor, 6)


def dimensions(text, product):
    out = {}
    for key, name in zip('wdhl', ('width', 'depth', 'height', 'length')):
        q = product.get(name)
        match = None
        if isinstance(q, dict):
            unit = q.get('unitCode') or q.get('unitText') or ''
            if re.fullmatch(r'INH|CMT|MMT|FOT|' + UNIT, str(unit), re.I):
                try:
                    out[key] = to_inches(q.get('value'), unit)
                except (ValueError, TypeError):
                    pass
        if isinstance(q, str):
            match = re.match(rf'^{NUM}\s*({UNIT})', q, re.I)
        match = match or re.search(rf'\b(?:{name}|{key})\b[ \t:=]*{NUM}\s*({UNIT})', text, re.I)
        if match and key not in out:
            out[key] = to_inches(*match.groups())
    pair = re.search(rf'{NUM}\s*({UNIT})?\s*[x×]\s*{NUM}\s*({UNIT})?\s*(?:[x×]\s*{NUM}\s*)?({UNIT})', text, re.I)
    if pair:
        a, au, b, bu, c, u = pair.groups()
        out.setdefault('w', to_inches(a, au or u))
        out.setdefault('d' if c else 'l', to_inches(b, bu or u))
        if c:
            out.setdefault('h', to_inches(c, u))
    return {k: v for k, v in out.items() if 1 <= v <= 600}


def extract(html, url, base=None):
    doc = ProductHTML()
    doc.feed(html)
    p = next(products(doc.ld), {})
    image = p.get('image')
    if isinstance(image, list):
        image = next(iter(image), None)
    if isinstance(image, dict):
        image = image.get('url') or image.get('contentUrl')
    return {'url': url, 'title': str(p.get('name') or doc.meta.get('og:title') or doc.title).strip()[:150],
            'image': web_url(image or doc.meta.get('og:image'), base or url),
            **dimensions(''.join(doc.text), p)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url')
    parser.add_argument('--html', type=Path)
    parser.add_argument('--out', type=Path, default=Path(__file__).resolve().parents[1] / 'app/data/products')
    args = parser.parse_args()
    url = web_url(args.url)
    if not url:
        parser.error('use an HTTP or HTTPS link without credentials')
    parts = urlsplit(url)
    # Match the browser's canonical path for ordinary HTTP(S) product links.
    url = parts._replace(netloc=parts.netloc.lower().removesuffix(':443' if parts.scheme == 'https' else ':80'), path=parts.path or '/').geturl()
    if args.html:
        with args.html.open('rb') as f:
            raw = f.read(LIMIT + 1)
        base, encoding = url, 'utf-8'
    else:
        with urlopen(Request(url, headers={'User-Agent': 'DesignStudio/1.0', 'Accept': 'text/html'}), timeout=10) as response:
            raw = response.read(LIMIT + 1)
            base, encoding = response.url, response.headers.get_content_charset('utf-8')
    if len(raw) > LIMIT:
        parser.error('product page exceeds 4 MB')
    data = extract(raw.decode(encoding, errors='replace'), url, base)
    args.out.mkdir(parents=True, exist_ok=True)
    output = args.out / (hashlib.sha256(url.encode()).hexdigest() + '.json')
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    print(output)


if __name__ == '__main__':
    main()
