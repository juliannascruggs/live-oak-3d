from pathlib import Path
import json
import shutil
import pytest
import pymupdf
from scene_permits import register_site

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT/'build/address-unattended-next/3309-goodwin-ave'

@pytest.mark.skipif(not (CASE/'topo.json').exists() or not shutil.which('tesseract'), reason='private city replay or OCR unavailable')
def test_verified_attachment_with_filled_parcel_is_read_without_manual_stations(tmp_path):
    folder = CASE/'city'
    report = json.loads((folder/'report.json').read_text())
    topo = json.loads((CASE/'topo.json').read_text())
    site = register_site(topo, (report, folder), tmp_path)
    assert site['site_page'] == 1
    assert site['parcel_fit_max_ft'] <= 3
    assert site['frontage_registration']['full_boundary_ft'] <= 3
    assert site['dimensioned_edges'] == 4
    assert site['status'] in ('partial', 'ready')
    # GIS exports may include redundant stations on a straight course.
    a,b,*rest = topo['lot']
    split = [(x+y)/2 for x,y in zip(a,b)]
    extra_station = register_site({**topo, 'lot':[a,split,b,*rest]}, (report, folder), tmp_path)
    assert extra_station['parcel_fit_max_ft'] == site['parcel_fit_max_ft']
    # Keep the input geometry and captions unchanged: the identical boundary
    # can't be accepted if neither direction agrees with the mapped street.
    bad_frontage = {**topo['frontage'], 'paths': [[(x+1000,y+1000) for x,y in p]
                                                for p in topo['frontage']['paths']]}
    with pytest.raises(ValueError, match='No filled parcel matches'):
        register_site({**topo, 'frontage': bad_frontage}, (report, folder), tmp_path)
