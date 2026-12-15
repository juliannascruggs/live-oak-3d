"""Refine the two registered lot snapshots without moving their floor or roof datums.

Usage: finish_lot_previews.py INPUT_DIR OUTPUT_DIR (distinct scene roots).
"""
import argparse
import json
from pathlib import Path

from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from permit_eaves import finish_eaves
from roof_wall_clip import clip_story_walls

BANISTER = '4700-banister-ln'
HERNDON = '803-herndon-ln'


def polygon(poly):
    return Polygon(poly).buffer(0)


def ring(poly):
    return list(orient(poly).exterior.coords)[:-1]


def finish_banister(house, site):
    lower, upper = house['floors']
    site['foundation']['replacesSlabEdge'] = True
    # The p3 second-floor area diagram is independently registered in the
    # rim. The parser's upper outline also contains outside plan ink; it is
    # not a valid wall boundary (e.g. w1_35 projects 10 ft past the facade).
    outline = polygon(house['story_bands'][0]['sections'][0]['poly'])
    for face in house['roof_facets']:
        face['wall_level'] = 1 if face['name'] == 'Upper hip' else 0
    roof = [f for f in house['roof_facets'] if f['wall_level'] == 1]
    clip_story_walls(upper, roof, outline, contain_exterior=True)
    # Use the registered rim for the second-story envelope, not the noisy
    # parser outline; existing attic cladding remains above the plate.
    upper['exterior_outline'] = ring(outline)
    upper['exterior_outline_src'] = house['story_bands'][0]['src']
    upper['exterior_outline_roof_limit'] = 'plate'
    # Eaves use the roof drawing's own outline, not parser wall endpoints.
    # Thickness is a nominal preview finish, not a surveyed dimension.
    fascia, soffits = finish_eaves(house['roof_facets'], {0: polygon(lower['outline']), 1: outline},
        .4, 'pdf:p7:roof perimeter; pdf:p10,11:eave profiles; nominal preview finish depth')
    house['roof_walls'] = [w for w in house['roof_walls'] if w['name'] != 'Permit fascia'] + fascia
    house['roof_details'] = soffits


def finish_herndon(house, site):
    lower = house['floors'][0]
    # Reconstruct a conceptual stem from the supported p4 floor faces and
    # adjoining wall widths. Do not extend it around the deck or carport.
    enclosed = unary_union([Polygon(r['poly'], r.get('holes', [])).buffer(0) for r in lower['rooms']
                             if not {'PORCH', 'DECK'}.intersection(r.get('labels', []))])
    enclosed = enclosed.buffer(.35, join_style=2).buffer(-.35, join_style=2)
    nearby = enclosed.buffer(.25)
    faces = [LineString([w['a'], w['b']]).buffer(w['t']/2, cap_style=2) for w in lower['walls']
             if not w.get('preview_excluded')]
    outline = unary_union([enclosed, *(w for w in faces if w.area and w.intersection(nearby).area > .1*w.area)])
    outline = outline.buffer(.35, join_style=2).buffer(-.35, join_style=2).simplify(.04, preserve_topology=True)
    if outline.geom_type != 'Polygon' or not 1450 < outline.area < 1650:
        raise ValueError('Herndon foundation lacks a connected supported footprint')
    site['foundation'] = dict(perimeter=ring(outline), top_ft=lower['z'],
                              src='pdf:p4:registered conditioned floor and paired wall faces; conceptual stem')
    site['grade_pads'] = [dict(perimeter=s['poly'], top_ft=s['top'], src=s['src']) for s in house['exterior_slabs']]
    porch = next(r for r in lower['rooms'] if 'PORCH' in r.get('labels', []))
    site['grade_pads'].append(dict(perimeter=porch['poly'], top_ft=lower['z']+porch.get('floor_offset', 0),src=porch['src']))
    # The lower rendered envelope extends beyond the conditioned stem at
    # the porch and deck. Keep even these wall faces clear of the ground;
    # the separate carport pad applies its lower slab datum independently.
    site['grade_pads'].append(dict(perimeter=lower['outline'], top_ft=lower['z'], src=lower['outline_src']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error('input and output must differ')
    for ident, finish in ((BANISTER, finish_banister), (HERNDON, finish_herndon)):
        inp, out = args.input/ident, args.output/ident
        house, site, facades = [json.loads((inp/f'{k}.json').read_text()) for k in ('house', 'site', 'facades')]
        finish(house, site)
        house.pop('facade_depth_priority', None)  # Surface ownership is enforced in the builder.
        site['placement']['foundation_status'] = 'Conceptual foundation and localized cut grade; not a survey or structural design'
        if ident == HERNDON:
            site['placement']['reason'] = 'Permit p2 parcel registration; p7–8 relative FFE/AAG; no verified absolute datum'
        out.mkdir(parents=True, exist_ok=True)
        for name, data in dict(house=house, site=site, facades=facades).items():
            # Keep the existing Banister site formatting so the raw DEM
            # remains independently diffable against the checked-in source.
            text = json.dumps(data, indent=2) if ident == BANISTER and name != 'facades' else json.dumps(data, separators=(',', ':'))
            (out/f'{name}.json').write_text(text+'\n')


if __name__ == '__main__':
    main()
