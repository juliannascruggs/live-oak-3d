#!/bin/bash
# Stage a single-file editor only after acceptance passes. Does not push.
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHONDONTWRITEBYTECODE=1 uv run -q python app/qa/photo_crosscheck.py --gate
QA_NO_WRITE=1 PYTHONDONTWRITEBYTECODE=1 uv run --with playwright --with ezdxf --with shapely --with pillow python app/qa/check.py --release
cp app/app.js app/model.js app/plan-data.js app/site-data.js app/permit-grade.js app/opening-data.js app/opening-layout.js build/
[ -f app/interior.js ] && cp app/interior.js build/ || true
[ -d app/data ] && rm -rf build/data && cp -r app/data build/ || true
(cd build && ~/.hermes/hermes-agent/node_modules/.bin/esbuild app.js --bundle --format=esm --minify --outfile=bundle.js --log-level=warning)
uv run -q python - <<'PY'
import re
h=open('app/index.html').read(); css=open('app/style.css').read(); js=open('build/bundle.js').read()
h=re.sub(r'<a[^>]*NOTES\.md[^<]*</a>','',h)
h=re.sub(r'<script type="importmap">.*?</script>','',h,flags=re.S)
h=re.sub(r'<link[^>]*style\.css[^>]*>','<style>'+css.replace('\\','\\\\')+'</style>',h)
h=re.sub(r'<script type="module"[^>]*>.*?</script>',lambda m:'<script type="module">'+js+'</script>',h,count=1,flags=re.S)
open('src/index.html','w').write(h)
bad=re.findall(r'(?:src|href)="(?!data:|https?:|#)[^"]*\.(?:js|css|md)"',h); assert not bad,bad
print('src ok',len(h))
PY
