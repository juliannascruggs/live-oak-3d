from pathlib import Path

import pymupdf
import pytest

from native_scale_build import build


PDF = Path(__file__).resolve().parents[1] / 'corpus/data/4619-tumalo-dr/city/permit_plans.pdf'


@pytest.mark.skipif(not PDF.is_file(), reason='Private permit fixture not cached')
def test_finish_offset_swing_reaches_original_structural_jambs(tmp_path):
    import json
    build(PDF, tmp_path, {8, 10}, [])
    preview = json.loads((tmp_path / 'whole-house-preview.json').read_text())
    ground = preview['floors'][0]
    hosts = {w['id']: w for w in ground['walls']}
    # Native p8: x=744.24..746.88, y=477.84..506.28; the leaf is inset.
    assert any(o['src'].endswith(':swing+jambs') and abs(o['width']-3.16)<.01
               and abs(hosts[o['wall']]['a'][0]-7.107)<.04 for o in ground['openings'])
