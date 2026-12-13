"""Transfer corroborated wall-local finishes without spreading them across a facade."""


def apply_reviewed_finishes(sides, rows, known_photos=None):
    seen = set()
    for row in rows:
        side, floor = row['side'], str(row['floor'])
        photos, marks = sorted(set(row['photos'])), sorted(set(row['wallMarks']))
        key = (side, floor, tuple(marks))
        if (side not in ('north', 'south', 'east', 'west') or len(photos) < 2 or not marks
                or row['material'] not in ('stucco_white', 'cmu_gray', 'wood_black', 'wood_light', 'glass', 'metal_black')
                or not row.get('note') or key in seen or (known_photos is not None and set(photos)-known_photos)):
            raise ValueError(f'Invalid reviewed finish: {row}')
        seen.add(key)
        zones = sides.setdefault(side, {}).setdefault('floors', {}).setdefault(floor, {}).setdefault('zones', [])
        zones.append(dict(material=row['material'], wallMarks=marks, photos=photos,
                          src='photo:' + ','.join(photos), note=row['note']))
