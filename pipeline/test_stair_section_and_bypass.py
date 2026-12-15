from pathlib import Path
import json

import pytest

from parse_plan_pdf import callout_doors, main, pocket_portals


def test_painted_bypass_requires_both_offset_leaves():
    import pymupdf

    record = ROOT / 'training/houses/4513-hank-ave/plans/Record Set.pdf'
    if not record.exists():
        pytest.skip('private permit fixture unavailable')
    with pymupdf.open(record) as doc:
        page = doc[3]
        schedule = callout_doors(page)

        class MissingLeaf:
            def __getattr__(self, name):
                return getattr(page, name)

            def get_drawings(self):
                # Remove just one painted sliding panel, not the caps or callout.
                return [d for d in page.get_drawings() if not (
                    d.get('fill') == (1, 1, 1) and abs(d['rect'].x0 - 1779.57) < .03
                    and abs(d['rect'].y0 - 1151.27) < .03)]

        assert any(e['tag'] == '5080' for _, e in pocket_portals(page, 18, schedule))
        assert not any(e['tag'] == '5080' for _, e in pocket_portals(MissingLeaf(), 18, schedule))


ROOT = Path(__file__).resolve().parents[1]


def test_hank_bypass_preserves_traced_room_areas(tmp_path):
    record = ROOT / 'training/houses/4513-hank-ave/plans/Record Set.pdf'
    if not record.exists():
        pytest.skip('private permit fixture unavailable')
    main(record, tmp_path, datum_pages=[5, 6, 7])
    top = json.loads((tmp_path / 'house.json').read_text())['floors'][1]
    apertures = [o for o in top['openings'] if 'tag-5080' in o['src'] and o.get('door_style') == 'bypass']
    assert len(apertures) == 1
    assert apertures[0]['width'] == pytest.approx(62/12, abs=.002)
    # The room inventory excludes drawing scraps, but the bypass repair must
    # still conserve the same floor geometry and retain the closet enclosure.
    assert len(top['rooms']) + len(top['uncounted_floor_faces']) == 18
    extra, = [r for r in top['rooms'] if r.get('boundary_status') == 'painted bypass enclosure']
    assert extra['area_sf'] == pytest.approx(12.0, abs=.1)
    areas = {r['label']: r['model_area_sf'] for r in top['room_size_checks']}
    # Removing verified dimension masks changes three clear-face areas.
    # Compare against the independent traces as well as the new exact result.
    assert areas == {'M. BDRM': 263.9, 'BDRM  3': 183.7, 'BDRM  2': 143.1, 'W.I.C.': 73.6}
    error_limits = {'M. BDRM': .0751, 'BDRM  3': .0788, 'BDRM  2': .0605, 'W.I.C.': .1095}
    assert all(r['area_error'] <= error_limits[r['label']] for r in top['room_size_checks'])
