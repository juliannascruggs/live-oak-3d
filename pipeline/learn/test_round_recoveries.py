import pymupdf
import pytest

from floor_viewports import split_viewports
from native_discovery import architectural_pages, discover_native
from native_scale import check, printed_prior


def test_combined_builder_sheet_requires_architectural_heading():
    with pymupdf.open() as doc:
        for heading in ('FLOOR PLANS - B1 FVM', 'ELECTRICAL PLANS'):
            p = doc.new_page(width=1200, height=800)
            p.insert_text((1070, 730), heading, fontsize=8)
            for x, title in ((310, '2ND FLOOR - 5903'), (810, '1ST FLOOR - 5903')):
                p.insert_text((x, 550), title)
                p.insert_text((x, 563), '''SCALE: 1/4" = 1'-0"''', fontsize=8)
                p.insert_text((x-170, 290), 'BEDROOM')
                p.insert_text((x-170, 345), 'BATH')
                for i in range(18):
                    p.draw_line((x-220+i, 120), (x-220+i, 496), width=.72)
                for i in range(8):
                    p.draw_line((x-220, 130+i*20), (x, 130+i*20), width=.72)
        assert [t[:2] for t in split_viewports(doc[0])] == [(0, 18), (1, 18)]
        assert not split_viewports(doc[1])
        found, _ = discover_native(doc)
        assert [s['page'] for s in found] == [1]


def test_named_overlay_only_removed_with_unique_peer():
    with pymupdf.open() as doc:
        for caption in ('SECOND FLOOR PLAN', 'SECOND FLOOR PLAN\nVISITABLE ROUTE DIAGRAM', 'SECOND FLOOR PLAN'):
            doc.new_page().insert_text((40, 50), caption)
        indexed = [dict(page=n, level=2) for n in (1, 2, 3)]
        assert architectural_pages(doc, indexed[:2]) == [1]
        assert architectural_pages(doc, indexed[1:2]) == [2]
        assert architectural_pages(doc, indexed) == [1, 2, 3]


@pytest.mark.parametrize('size,expected', [((1224,792),9), ((2448,1584),18), ((1300,792),None)])
def test_qualified_scale_uses_physical_media(size, expected):
    with pymupdf.open() as d:
        p = d.new_page(width=size[0], height=size[1])
        p.insert_text((30,30), '''1/8" = 1'-0" @ 11x17\n1/4" = 1'-0" @ 22x34''')
        assert printed_prior(p, 18) == expected


@pytest.mark.parametrize('stretch,expected', [(1, 'PASS'), (1.03, 'UNKNOWN')])
def test_dimension_dots_at_witness_stations(stretch, expected):
    with pymupdf.open() as d:
        p = d.new_page(width=900,height=900)
        for axis in (0,1):
            pt = lambda a,b: (b,a) if axis else (a,b)
            for i,feet in enumerate((23,29,18)):
                a,c=170,55+i*24
                z=a+feet*18*(stretch if axis else 1)
                p.draw_line(pt(a+2.5,c),pt(z-2.5,c),width=.26)
                for x in (a,z):
                    p.draw_line(pt(x,c+1),pt(x,c+18),width=.26)
                    p.draw_circle(pt(x,c),2.5,color=None,fill=(0,0,0))
                s=f"{feet}'-0\""; m=(a+z)/2; w=pymupdf.get_text_length(s,fontsize=6)/2
                p.insert_text(pt(m+w if axis else m-w,c-2),s,fontsize=6,rotate=90*axis)
        assert check(p,18,True)['status']==expected
