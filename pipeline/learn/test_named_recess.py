import cv2
import numpy as np
from shapely.geometry import Point, box
from named_recess import recover_named_recesses


def test_entry_is_a_named_walk_target_only_with_enclosing_ink():
    gray = np.full((300,400),255,np.uint8)
    shell = box(30,70,175,230)
    cv2.rectangle(gray,(135,110),(260,210),0,2)
    labels = [dict(name='hall',text='ENTRY',at=(220,160))]
    rows = recover_named_recesses(gray, shell, [], labels, 12)
    assert len(rows)==1 and rows[0][0]['text']=='ENTRY' and rows[0][1].covers(Point(220,160))
    gray[107:114,185:230]=255
    assert recover_named_recesses(gray, shell, [], labels, 12)==[]
