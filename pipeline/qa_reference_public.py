"""Real public Match a look regression, using only CC-licensed Wikimedia images.
Modular Exterior.jpg: Riverview Homes, Inc., CC BY-SA 3.0.
Pass --upload with a browser-normalized JPEG to test actual phone wire format.
"""
import argparse
import base64
import json
import re
import time
from urllib.request import Request, urlopen

API = 'https://api.designease.org/house3d-api/photo'
REFERENCE = 'https://upload.wikimedia.org/wikipedia/commons/f/fd/Modular_Exterior.jpg'
ORIGIN = 'https://designease.org'


def read_reference(items, api=API):
    start = time.monotonic()
    headers = {'Origin': ORIGIN, 'Content-Type': 'application/json'}
    body = json.dumps(items).encode()
    with urlopen(Request(api, data=body, headers=headers), timeout=20) as response:
        assert response.status == 202, response.status
        assert response.headers['Access-Control-Allow-Origin'] == ORIGIN
        job = json.load(response)['id']
    assert re.fullmatch('[0-9a-f]{32}', job)
    while time.monotonic() - start < 65:
        with urlopen(Request(f'{api}/{job}', headers={'Origin': ORIGIN}), timeout=15) as response:
            assert response.headers['Access-Control-Allow-Origin'] == ORIGIN
            result = json.load(response)
        if result['status'] != 'reading':
            print(json.dumps({'job': job, 'seconds': round(time.monotonic()-start, 2), 'request_bytes': len(body), **result}), flush=True)
            assert result['status'] == 'reference', result['status']
            from reference_style import parse_read
            look = parse_read(result['look'])
            assert any(look[k] for k in ('cladding', 'roof', 'frames', 'trim', 'roofCharacter')), look
            return
        time.sleep(1.25)
    raise AssertionError(f'{job}: exceeded 65-second browser timeout')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default=REFERENCE)
    parser.add_argument('--upload')
    parser.add_argument('--api', default=API)
    args = parser.parse_args()
    if args.upload:
        with open(args.upload, 'rb') as f:
            items = [{'image': base64.b64encode(f.read()).decode()}]
    else:
        items = [{'url': args.url}]
    read_reference(items, args.api)
