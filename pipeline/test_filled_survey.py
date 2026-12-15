import pymupdf
from shapely.geometry import LineString
from filled_survey import band_runs, course_polygon


def test_filled_boundary_uses_midline_and_bridges_dashes():
    with pymupdf.open() as doc:
        page = doc.new_page()
        for a, b, x, y in [(50,50,350,50),(350,50,350,245),(350,245,50,245),(50,245,50,50)]:
            for lo, hi in [(0,.46),(.49,.51),(.54,1)]:
                ax,bx=sorted([a+lo*(x-a),a+hi*(x-a)])
                ay,by=sorted([b+lo*(y-b),b+hi*(y-b)])
                page.draw_rect((ax-(x==a)*.75,ay-(y==b)*.75,bx+(x==a)*.75,by+(y==b)*.75),color=None,fill=(0,0,0))
        runs = band_runs(page)
        hints=[((200,40),100),((360,150),65),((200,255),100),((40,150),65)]
        poly,scale,_=course_polygon(runs,hints)
        assert abs(scale-3)<.001
        assert poly.boundary.hausdorff_distance(LineString([(50,50),(350,50),(350,245),(50,245),(50,50)]))<.01
        import pytest
        with pytest.raises(ValueError):
            course_polygon(runs,[*hints[:3],(hints[3][0],68)])
