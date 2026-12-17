#!/usr/bin/env python3
"""Validate three cached IKEA previews; network mode requires supplier permission."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

BASE = 'https://web-api.ikea.com/us/en/rotera/static/models/'
ITEMS = {
    '90265388': ('sektion-base-cabinet-white', (24, 30, 24)),
    '20505947': ('enkoeping-door-white-wood-effect', (18, 30, None)),
    '80505954': ('enkoeping-door-white-wood-effect', (24, 30, None)),
}
CACHE = Path.home() / '.hermes/cache/scratch/3d-probe'


def inspect(buf: bytes, sku: str) -> dict[str, object]:
    magic, version, size, n, chunk = struct.unpack_from('<4sIII4s', buf)
    if (magic, version, size, chunk) != (b'glTF', 2, len(buf), b'JSON') or n > len(buf) - 20:
        raise ValueError(f'{sku}: invalid GLB header')
    doc = json.loads(buf[20:20+n])
    names = [i.get('name', '') for i in doc.get('images', [])]
    if not any(name.startswith(sku + '_') for name in names):
        raise ValueError(f'{sku}: missing SKU identity in embedded texture names')
    if any('uri' in i for i in doc.get('images', []) + doc.get('buffers', [])):
        raise ValueError(f'{sku}: unexpected external dependency')
    # These specific assets have a single untransformed scene node; fail on drift.
    node, = doc['nodes']
    scene = doc['scenes'][doc.get('scene', 0)]
    if scene['nodes'] != [0] or any(k in node for k in ('matrix', 'translation', 'scale', 'rotation', 'children')):
        raise ValueError(f'{sku}: unsupported scene transform')
    primitives = doc['meshes'][node['mesh']]['primitives']
    pos = [doc['accessors'][p['attributes']['POSITION']] for p in primitives]
    if not pos or any(a['count'] < 3 for a in pos):
        raise ValueError(f'{sku}: no mesh geometry')
    lo = [min(a['min'][i] for a in pos) for i in range(3)]
    hi = [max(a['max'][i] for a in pos) for i in range(3)]
    span = [b-a for a,b in zip(lo,hi)]
    slug, dims = ITEMS[sku]
    if any(abs(v/0.0254 - dim) > 0.2 for v, dim in zip(span, dims) if dim is not None):
        raise ValueError(f'{sku}: bounding box differs from catalog nominal by more than 0.2 in')
    return dict(supplier='IKEA US', sku=sku, product_url=f'https://www.ikea.com/us/en/p/{slug}-{sku}/', asset_url=BASE+f'{sku}-mini.glb', format='GLB 2', bytes=len(buf), sha256=hashlib.sha256(buf).hexdigest(), vertices=sum(a['count'] for a in pos), bounds_min_m=lo, bounds_max_m=hi, span_m=span, nominal_catalog_whd_in=dims, extensions_required=doc.get('extensionsRequired', []), sku_evidence=names, public_app_cleared=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--supplier-authorized-fetch', action='store_true', help='Use only with explicit permission for automated Rotera access; robots.txt disallows crawling')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    results = []
    for sku in ITEMS:
        if not args.supplier_authorized_fetch:
            results.append(inspect((CACHE / f'{sku}.glb').read_bytes(), sku))
            continue
        url = BASE + f'{sku}-mini.glb'
        with tempfile.TemporaryDirectory(dir=CACHE) as td:
            part = Path(td) / 'model.glb'
            meta = subprocess.check_output(['curl', '-fsS', '--proto', '=https', '--max-time', '20', '--max-filesize', '10000000', '-D', str(Path(td) / 'headers'), '-o', str(part), '-w', '%{http_code}', url], text=True)
            if meta != '200':
                raise ValueError(f'{sku}: unexpected HTTP {meta}')
            row = inspect(part.read_bytes(), sku)
            row['http_status'] = int(meta)
            row['cors_allow_origin'] = next((line.split(':',1)[1].strip() for line in (Path(td) / 'headers').read_text().splitlines() if line.lower().startswith('access-control-allow-origin:')), None)
            part.replace(CACHE / f'{sku}.glb')
        results.append(row)
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
