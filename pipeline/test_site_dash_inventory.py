from pathlib import Path

import pymupdf
import pytest

from scene_registration import site_outline_diagnostics


PDF = Path(__file__).resolve().parents[1] / 'build/cold-address-final/1703-pasadena-dr/city/permit_plans.pdf'


def test_combined_site_outline_is_not_conditioned_house():
    if not PDF.exists():
        pytest.skip('Private permit replay input not available')
    with pymupdf.open(PDF) as doc:
        lot = [(1282.56,452.304),(1678.56,452.304),(1678.56,1420.92),(1282.56,1420.92)]
        audit = site_outline_diagnostics(doc[1],lot,7.2)
        assert audit['conditioned_sqft']==2036
        assert audit['carport_exemption_sqft']==344
        assert audit['mixed_outline_sqft']==pytest.approx(2380,abs=3)
        assert audit['status']=='mixed-area candidate; not a wall footprint'
