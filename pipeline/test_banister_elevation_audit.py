from pathlib import Path
import json
import pymupdf
import pytest
from permit_windows import audit_banister_elevations

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT/'training/houses/4700-banister-ln/plans/RECORD SET.pdf'
SAVED = ROOT/'app/data/scenes/4700-banister-ln/house.json'

@pytest.mark.skipif(not PDF.is_file(), reason='Private permit source not installed')
def test_five_windows_match_elevations_and_false_sixth_is_rejected():
    model = json.loads(SAVED.read_text())
    with pymupdf.open(PDF) as doc:
        rows = audit_banister_elevations(doc, model)
        assert {r['tag'] for r in rows if r['status']=='pass'} == {'C','C2','O','O2','H'}
        assert {r['tag'] for r in rows if r['status']!='pass'} == {'o1_11'}
        for f in model['floors']:
            for o in f['openings']:
                if o.get('tag')=='C': o['head']+=.5
        rows = {r['tag']:r for r in audit_banister_elevations(doc, model)}
        assert rows['C']['status']=='mismatch'
        assert abs(rows['C']['head_error_in']-6)<.05
