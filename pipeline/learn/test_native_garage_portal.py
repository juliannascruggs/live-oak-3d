"""Exact-source positive and missing-evidence controls for the garage passage."""
from pathlib import Path
import pytest
import pymupdf
from native_garage_portal import faceted_garage_gaps


def test_ermis_faceted_swing_between_gray_caps():
    pdf=Path(__file__).resolve().parents[1]/'corpus/data/7905-ermis-farm-rd/city/permit_plans.pdf'
    if not pdf.is_file(): pytest.skip('private permit not cached')
    with pymupdf.open(pdf) as doc:
        page=doc[14]
        ink=page.get_drawings()
        target=(386.4,413.4,376.92,379.44)
        assert target in faceted_garage_gaps(ink,9)
        assert target not in faceted_garage_gaps([d for d in ink if d['seqno']!=1133],9)
        assert target not in faceted_garage_gaps([d for d in ink if d.get('fill') is None],9)
