import pymupdf
import pytest
from floor_viewports import split_viewports


def test_numbered_floor_index_rejects_missing_elevation_sheet():
    from numbered_floor_sheets import indexed_buildings
    with pymupdf.open() as doc:
        index=doc.new_page(width=800,height=800)
        for y,code,title in [(100,'A-2','DIMENSIONED FLOOR PLANS (HOUSE-1)'),(120,'A-4','BUILDING ELEVATIONS (HOUSE-1)'),
                             (140,'A-5','BUILDING ELEVATIONS (HOUSE-1)'),(160,'A-6','ROOF PLAN (HOUSE-1)')]:
            index.insert_text((20,y),code)
            index.insert_text((100,y),title)
        for code in ('A-4','A-2','A-6','A-5'):
            doc.new_page(width=800,height=800).insert_text((750,750),code)
        assert indexed_buildings(doc,['HOUSE-1'])=={'HOUSE-1':{'floor':[3],'elevations':[2,5],'roof':[4]}}
        doc.delete_page(4)
        with pytest.raises(ValueError,match='A-5'):
            indexed_buildings(doc,['HOUSE-1'])


def test_lower_upper_views_ignore_alternate_print_size_scale():
    with pymupdf.open() as doc:
        pg=doc.new_page(width=2400,height=1584)
        for x,y,t in [(350,1175,'UPPER'),(1600,1236,'LOWER')]:
            pg.insert_text((x,y),f'{t} LEVEL FLOOR PLAN',fontsize=20)
            pg.insert_text((x,y+22),'SCALE : 1/4"=1\'-0"',fontsize=16)
            pg.insert_text((x,y+34),'SCALE : 1/8"=1\'-0" ON 11 X 17 SHEET',fontsize=16)
            pg.draw_rect((x,y-600,x+330,y-100),width=1)
        rows=split_viewports(pg)
        assert [(level,scale) for level,scale,_ in rows]==[(0,18),(1,18)]
        assert rows[0][2].rect.x0 > 700 > rows[1][2].rect.x0
