"""Assemble the private plain HTML input to the encrypted page publisher."""
import argparse
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'app'
PARTS = ('house', 'facades', 'site')


def replace_one(html, pattern, replacement):
    html, count = re.subn(pattern, lambda _: replacement, html, flags=re.S)
    if count != 1:
        raise ValueError(f'Expected one template match for {pattern}, got {count}')
    return html


def assemble(bundle):
    registry = json.loads(subprocess.check_output([
        'node', '--input-type=module', '-e',
        'import scenes from "./app/scene-index.js"; console.log(JSON.stringify(scenes));',
    ], cwd=ROOT, text=True))
    scripts = []
    seen = set()
    for scene in registry:
        slug = scene['id']
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug) or slug in seen:
            raise ValueError(f'Invalid or duplicate scene ID: {slug}')
        seen.add(slug)
        directory = APP / 'data' / 'scenes' / slug
        finish = directory / 'finishes.json'
        if finish.is_file():
            data = json.loads(finish.read_text())
            public = {'version':data['version'], 'finishes':{key:{k:row[k] for k in ('color','family')}
                     for key,row in data['finishes'].items()}}
            material_data = json.dumps(public, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c')
            scripts.append(f'<script type="application/json" id="scene-finishes-{slug}">{material_data}</script>')
        if not scene.get('generated'):
            continue
        parts = {part: json.loads((directory / f'{part}.json').read_text()) for part in PARTS}
        # HTML's raw-text script parser would otherwise recognize a closing tag in JSON.
        payload = json.dumps(parts, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c')
        scripts.append(f'<script type="application/json" id="scene-parts-{slug}">{payload}</script>')

    html = (APP / 'index.html').read_text()
    css = (APP / 'style.css').read_text()
    js = bundle.read_text()
    html = re.sub(r'<a[^>]*NOTES\.md[^<]*</a>', '', html)
    html = replace_one(html, r'<script type="importmap">.*?</script>', '')
    html = replace_one(html, r'<link[^>]*style\.css[^>]*>', f'<style>{css}</style>')
    html = replace_one(html, r'<script type="module"[^>]*>.*?</script>',
                       '\n'.join([*scripts, f'<script type="module">{js}</script>']))
    if re.search(r'(?:src|href)="(?!data:|https?:|#)[^"]*\.(?:js|css|md)"', html):
        raise ValueError('Unexpected relative script, stylesheet, or notes link')
    return html, len(scripts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    html, scenes = assemble(args.bundle)
    args.output.write_text(html)
    print(f'Assembled {args.output}: {len(html.encode()):,} bytes, {scenes} generated scenes embedded')
