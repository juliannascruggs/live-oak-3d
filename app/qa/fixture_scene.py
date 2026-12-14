"""Check world-space interior object meshes, not just plan source rectangles."""
from plan_overlay import footprint


def check(rows):
    tol = 1 / 48
    errors = []
    count = 0
    for level, objects in enumerate(rows):
        def solid(r):
            heights = [y for _,y,_ in r['pts']]
            return r['name'], min(heights), max(heights), footprint(r)
        walls = [solid(r) for r in objects if r['kind']=='wall' and r['wallName'].startswith('Facade ')]
        for part in objects:
            if not part.get('interiorObject', part['kind']=='fixture'):
                continue
            count += 1
            name, low, high, shape = solid(part)
            for wall, bottom, top, band in walls:
                if min(high, top)-max(low,bottom)>tol and shape.intersection(band.buffer(-tol)).area>tol**2:
                    errors.append((level, name, wall))
    return {'pass': count>0 and not errors, 'checked': count, 'errors': errors}
