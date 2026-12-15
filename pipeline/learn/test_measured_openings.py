import cv2
import numpy as np
from raster_house import measured_openings


def test_wide_cased_opening_requires_both_drawn_caps_and_clear_ink():
    g = np.full((500,650),255,np.uint8)
    runs = [(0,30,180,250,16),(0,420,610,250,16)]
    for _,a,b,m,t in runs:
        cv2.rectangle(g,(a,m-t//2),(b,m+t//2),0,2)
    assert list(measured_openings(g,runs,40)) == [(0,180,420,250,16,'cased-gap')]
    cv2.line(g,(180,250),(420,250),0,2)
    assert not list(measured_openings(g,runs,40))
    g[230:271,410:429] = 255
    g[246:255,190:410] = 255
    assert not list(measured_openings(g,runs,40))


def test_narrow_swing_requires_leaf_arc_and_both_measured_jambs():
    g = np.full((500,650),255,np.uint8)
    runs = [(0,30,180,250,16),(0,260,610,250,16)]
    for _,a,b,m,t in runs:
        cv2.rectangle(g,(a,m-t//2),(b,m+t//2),0,2)
    cv2.line(g,(180,250),(180,330),0,2)
    cv2.ellipse(g,(180,250),(80,80),0,0,90,0,2)
    assert list(measured_openings(g,runs,40)) == [(0,180,260,250,16,'swing-and-jamb-gap')]
    g[265:,190:] = 255
    assert not list(measured_openings(g,runs,40))


def test_double_swing_uses_full_jamb_width():
    g = np.full((500,650),255,np.uint8)
    runs = [(0,30,180,250,16),(0,380,610,250,16)]
    for _,a,b,m,t in runs:
        cv2.rectangle(g,(a,m-t//2),(b,m+t//2),0,2)
    for hinge,angles in ((180,(0,90)),(380,(90,180))):
        cv2.line(g,(hinge,250),(hinge,350),0,2)
        cv2.ellipse(g,(hinge,250),(100,100),0,*angles,0,2)
    assert list(measured_openings(g,runs,40)) == [(0,180,380,250,16,'double-swing')]
    g[260:,330:] = 255
    assert not list(measured_openings(g,runs,40))
