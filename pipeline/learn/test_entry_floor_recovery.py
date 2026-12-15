import cv2
import numpy as np
from shapely.geometry import Point, box
from floor_support import recover_circulation


def test_readable_label_selects_ink_enclosed_recess_not_exterior():
    gray=np.full((300,400),255,np.uint8)
    shell=box(30,70,175,230)
    cv2.rectangle(gray,(135,110),(260,210),0,2)
    labels=[dict(name='hall',text='ENTRY',at=(220,160))]
    recovered=recover_circulation(gray,shell,labels,12)
    assert len(recovered)==1
    assert recovered[0].covers(Point(220,160))
    assert not recovered[0].covers(Point(280,160))
    gray[107:114,185:230]=255
    assert recover_circulation(gray,shell,labels,12)==[]
