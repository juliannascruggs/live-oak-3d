"""Structural and regression checks for the planning-tool hardware export."""
import json
from pathlib import Path

p = Path(__file__).with_name('hardware-rules.json')
d = json.loads(p.read_text())
skus = d['skus']
by_sku = {x['sku']: x for x in skus}
assert len(by_sku) == len(skus) >= 60
assert len({x['id'] for x in skus}) == len(skus)
assert set(d['rules']) == {'hinges', 'slides', 'drawerBox', 'locking', 'ikea', 'revAShelfSelect'}
for x in skus:
    assert set(x['minOpening']) == set('whd')
    assert x['system'] in ('ikea', 'blum-frameless', 'universal')
    assert x['offer']['quantityPerOrderUnit'] >= 1
    assert x['priceUsd'] is None or x['priceUsd'] > 0
    assert x['priceUsd'] == x['offer']['priceUsd']
    assert x['specUrls'] and x['url'].startswith('https://')
    for fit in x['fitByConstructionIn'].values():
        assert set(fit) == set('whd') and all(v > 0 for v in fit.values())
        if x['fitMode'] == 'opening_screen' and x['productEnvelopeIn']:
            assert all(fit[k] >= x['productEnvelopeIn'][k] for k in 'whd')
for row in d['rules']['slides']['rows']:
    assert row['insideWidthDeductionMm'] == (49 if row['series'] == '563F' else 42)
    assert row['sku'] in by_sku and by_sku[row['sku']]['offer']['unit'] == 'pair'
    assert row['minInsideDepthMm'] > row['drawerLengthMm']
    if row.get('rearBracketSku'):
        assert row['rearBracketSku'] in by_sku and row['rearDepthMaxMm'] >= row['rearDepthMinMm']
for family in d['rules']['locking']['families'].values():
    assert all(by_sku[family[k]]['kind'] == 'locking-device' for k in ('leftSku','rightSku'))
for row in d['rules']['hinges']['applications']:
    assert row['sku'] in by_sku
    assert all(by_sku[s]['kind'] == 'plate' for s in row.get('plateSkuByHeightMm',{}).values())
for row in d['rules']['ikea']['drawerKits']:
    assert by_sku[row['sku']]['system'] == 'ikea'
    assert by_sku[row['sku']]['offer']['unit'] == 'kit'
assert by_sku['4VLWCSC-1535DM-1']['fitByConstructionIn']['faceFrameOverlay']['w'] == 11.5
assert by_sku['4WCSC-2150DM-2']['minOpening']['d'] == 22.125
assert by_sku['5PSP-15SC-CR']['minOpening'] == dict(w=15,h=22,d=21.66)
assert by_sku['71T6550']['attributes']['softClose'] is False
print(f'{len(skus)} unique SKUs; {len(d["rules"]["slides"]["rows"])} slide rows; all hardware data checks passed')
