import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from joint_geometry import register, depth_xyz, place_camera, native_intrinsics
from PIL import Image


@pytest.mark.parametrize('size,extent', [((1000, 667), (392, 266)), ((1000, 1500), (266, 392))])
def test_patch_aligned_padding_and_native_calibration(size, extent):
    from joint_reconstruct import preprocess
    image, affine = preprocess(Image.new('RGB', size, (7, 7, 7)), 392, 255)
    ys, xs = np.where(image[:, :, 0] == 7)
    assert (np.ptp(xs)+1, np.ptp(ys)+1) == extent
    assert np.allclose((affine @ [size[0]/2, size[1]/2, 1])[:2], [196, 196])
    expected = np.array([[600.,0,size[0]/2+10],[0,600.,size[1]/2-13],[0,0,1]])
    assert np.allclose(native_intrinsics(affine @ expected, affine, square_pixels=True), expected)


def test_square_pixel_prior_neutralizes_axis_bias_without_moving_center():
    affine = np.array([[.392,0,0],[0,266/667,63],[0,0,1.]])
    k = affine @ [[600.,0,480],[0,800.,325],[0,0,1]]
    native = native_intrinsics(k, affine, square_pixels=True)
    assert native[0,0] == pytest.approx(np.sqrt(600*800))
    assert native[1,1] == native[0,0]
    assert np.allclose(native[:2,2], [480,325])
    assert native_intrinsics(k, affine)[1,1]/native_intrinsics(k, affine)[0,0] == pytest.approx(4/3)



def test_cluster_registration_is_independent_and_singletons_abstain():
    from joint_listing import group_indices, fit_clusters
    rows = [dict(id=f'P{i}', type='exterior' if i < 3 else 'interior') for i in range(6)]
    groups = group_indices(rows, {'outside':['P0','P1','P2'], 'kitchen':['P3','P4'], 'hall':['P5']})
    with pytest.raises(ValueError, match='exactly once'):
        group_indices(rows, {'outside':['P0','P1','P2'], 'kitchen':['P3','P3','P4']})
    a = np.random.default_rng(5).normal(size=(240,3))
    view = np.repeat(np.arange(6), 40)
    b = np.where((view<3)[:,None], 5*a + [10,0,0], 3*a + [-20,2,1])
    fit = np.ones(len(a), dtype=bool)
    fit[::4] = False
    b[~fit] += 200
    transforms, report = fit_clusters(a,b,view,fit,groups,rows,.1)
    assert set(transforms) == {'outside','kitchen'}
    assert report['outside']['scale_ft'] == pytest.approx(5)
    assert report['kitchen']['scale_ft'] == pytest.approx(3)
    assert report['kitchen']['fitting_inlier_views'] == ['P3','P4']
    assert 'registration_failure' in report['hall']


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
