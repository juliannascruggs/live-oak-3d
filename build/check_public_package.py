"""Fail closed on the public package's saved scene inventory and common private markers."""
from pathlib import Path
import re
import sys

html = Path(sys.argv[1]).read_text()
assert re.findall(r'id="scene-(?:parts|finishes)-([^"]+)"', html) == ['900-w-live-oak-st'], 'Public scene inventory is not exactly Live Oak'
for pattern in (r'render-password|render-auth|PBKDF2|AES-GCM', r'4513[ -]hank|4700[ -]banister|803[ -]herndon|3007[ -]garden', r'/Users/|kktnubehmvicov7zefnndug2n4|(?:ghp_|github_pat_|ops_eyJ)[\w-]+', r'[\w.+-]+@[\w-]+\.(?:com|org|net|edu)\b'):
    assert not re.search(pattern, html, re.I), f'Unexpected string matching {pattern}'
print('PASS public package: Live Oak only, no password or private markers')
