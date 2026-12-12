"""Convert reviewed elevation picks to a station-keyed height schedule.

Usage: python pipeline/elevation_openings.py [picks.json] [output.json]
Input is source observations, not inferred architectural correspondence. A
view's runs list the facade's matched opening IDs in sheet left-to-right order.
Unknown or obstructed apertures must be omitted, not given synthetic picks.
"""
import json
import sys
from pathlib import Path


def read_heights(source):
    heights = {}
    for view in source['views']:
        g, u = view['ffRows']
        if not (g > u >= 0 and view['ffSeparationIn'] > 0):
            raise ValueError(f"Invalid elevation calibration: {view['source']}")
        scale = view['ffSeparationIn'] / (g - u)
        for run in view['runs']:
            ids, picks = run['ids'], run['picks']
            if len(ids) != len(picks) or any(a[0] >= b[0] for a, b in zip(picks, picks[1:])):
                raise ValueError(f"Opening count or order inconsistent: {ids}")
            datum = view['ffRows'][run['floor']]
            for opening, (x, sill, head) in zip(ids, picks, strict=True):
                if opening in heights or not 0 <= head < sill <= datum + 1:
                    raise ValueError(f'Invalid or duplicate pick: {opening}')
                heights[opening] = dict(sillIn=round(max(0, (datum-sill)*scale), 2),
                                        headIn=round((datum-head)*scale, 2),
                                        method='elevation', evidence=f"{view['source']} x={x}, sill/head y={sill}/{head}, FFL y={datum}",
                                        toleranceIn=3)
    return {'openings': heights, 'fallback': source['fallback'], 'alignments': source['alignments']}


if __name__ == '__main__':
    folder = Path(__file__).resolve().parent
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else folder / 'opening_height_picks.json'
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else folder / 'opening_heights.json'
    output.write_text(json.dumps(read_heights(json.loads(source.read_text())), indent=2) + '\n')
