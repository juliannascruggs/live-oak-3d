import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from joint_geometry import register, depth_xyz, place_camera, native_intrinsics


def test_single_transform_with_outliers_and_views():
    rng = np.random.default_rng(3)
    a = rng.normal(size=(800,3))
    q = Rotation.from_rotvec([.4,-.5,.7]).as_matrix()
    b = 6*a @ q.T + [13,2,-4]
    views = np.repeat(np.arange(8),100)
    b[views == 7] += 20
    b[::3] = rng.normal(size=b[::3].shape)*10
    s,r,t,ok = register(a,b,views,.2)
    assert np.allclose(s,6) and np.allclose(r,q) and np.allclose(t,[13,2,-4])
    assert set(views[ok]) == set(range(7))


def test_single_view_and_planar_models_not_registration():
    rng = np.random.default_rng(1)
    a = rng.normal(size=(80,3)); b = 4*a
    with pytest.raises(ValueError):
        register(a,b,np.zeros(80),.2)
    a[:,2] = b[:,2] = 0
    with pytest.raises(ValueError):
        register(a,b,np.repeat(np.arange(4),20),.2)


def test_unpadding_and_similarity_preserve_image_projection():
    r = Rotation.from_rotvec([.7,.3,-.5]).as_matrix()
    ext = np.column_stack((r,[.2,-.4,.5]))
    k = np.array([[210,0,140],[0,220,140],[0,0,1.]])
    a = np.array([[.186,0,47],[0,.186,78],[0,0,1.]])
    kn = native_intrinsics(k,a)
    px = np.array([[110.,155.5],[224.5,144.]])
    xyz = depth_xyz(px,np.array([4.,5.]),k,ext)
    q = Rotation.from_rotvec([-.5,.2,.3]).as_matrix()
    s,t = 8,[1.,5.,-3.]
    eye, rot = place_camera(ext,s,q,t)
    scene = s*xyz@q.T+t
    rays = (scene-eye)@rot.T @ kn.T
    expected = np.c_[px,np.ones(2)] @ np.linalg.inv(a).T
    assert np.allclose(rays[:,:2]/rays[:,2:], expected[:,:2])
