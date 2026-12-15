"""Reviewed PDF vector selectors, locked to the approved Record Set hashes.

Coordinates in this file are sheet points or elevation-derived feet, not editor
geometry. The mesh compiler reads the actual private PDF on each build.
"""
HANK = 'f040cb15368a0e1e8647da3b4fc3f2b238038078a1b684b1cdf38a235f1d2893'
BANISTER = '95c886591dbfb3accbe61a76f7fa1ab51885f6ebd21dcfd03d5470a6b8ee1324'

# A6 is drawn in the same viewport as the first floor. The normalized
# floor origin comes from unique room text on that floor (see compiler).
HANK_LAYOUT = dict(page=8, elevations=(5,6), floor_page=3,
                   labels=('GARAGE','KITCHEN'), sheet_delta=(0,0))
# Register A2.2 to p6 using parallel exterior faces at roof x=1076.12,
# 1199.12 and 2002.04 vs p6 x=900.6, 1023.6 and 1826.4. The long
# opposite eaves check against p6 y=538.4 and 1260.9, inset 27 pt.
BANISTER_LAYOUT = dict(page=7, elevations=(10,11), floor_page=6,
                       labels=('LAUNDRY','MASTER BEDRM'), sheet_delta=(175.52,-43.32))
LAYOUTS = {HANK:HANK_LAYOUT, BANISTER:BANISTER_LAYOUT}

# Roof sheet A2.2: 1.44 pt visible upper courses, .84 pt lower courses;
# annotate each polygonized face by an interior pick, fall arrow, and plane
# station. The roof top and bottom eave datums come from A3.0/A3.1.
BANISTER_PATHS = (0,1,2,3,5,7,8,10,12,14,16,17,19,21,23,25,27,31,33,35,38,39,41,42,43,44,45,46,47,48,49,72,73,88,89)
BANISTER_UPPER = (
    (1621,781,0,1,667.52), (1514,682,-1,0,1628.24),
    (1778,794,-1,0,1841.24), (1863,994,0,1,921.08),
    (1514,1114,-1,0,1628.24), (1095,670,1,0,1049.12),
    (1184,689,0,-1,762.80), (1297,917,1,0,1172.12),
    (1400,1130,0,-1,1244.48), (1339,542,0,1,468.08),
    (1993,1138,-1,0,2029.04), (1756,1138,0,-1,1210.76),
)
BANISTER_LOWER = (
    (1657,554,0,-1,679.52), (1667,398,1,0,1560),
    (1443,391,0,1,313.52), (1892,497,-1,0,2002.04),
    (1211,391,1,0,1172.12), (1705,617,0,-1,732.08),
    (1781,381,0,1,279.80), (1892,827,-1,0,1942.64),
    (1757,619,1,0,1619.48),
)
# A6 path 54 roof outlines; A3 rear FFE 1364.42 and A3 front FFE 627.19.
# Heights are upper skin edges, not the lower fascia or beam edges.
HANK_CANOPIES = (
    ('Rear lower canopy 1', (388.25,800.80,433.25,902.05), (8/12,0), 388.25, (1364.42-1206.35)/18),
    ('Rear lower canopy 2', (388.25,977.80,433.25,1079.05), (8/12,0), 388.25, (1364.42-1206.35)/18),
    ('Front lower canopy', (1782.50,900.92,1827.50,1115.42), (-8/12,0), 1827.50, (627.19-469.13)/18),
)

# A4 right elevation: 90-point eaves (5 ft), top line 332.94, datum 691.76.
HANK_DORMERS = ((1452.50,1542.50),(1560.50,1650.50),(1668.50,1758.50))

# A6: retained parent facets of the three gables and the master wing; each
# edge is an actual plan pick. Windows, dormer carriers and balcony deck
# are not exterior roofing surfaces. The small assemblies remain separate.
HANK_FACETS = (
    ('west gable north', [(424.25,720.92),(772.37,720.92),(772.37,906.17),(424.25,906.17)], (0,1), 906.17, 30.01),
    ('west gable south', [(424.25,906.17),(772.37,906.17),(772.37,1091.42),(424.25,1091.42)], (0,-1), 906.17, 30.01),
    ('central gable north', [(772.37,720.92),(933.50,720.92),(933.50,693.92),(1006.62,693.92),(1033.25,720.55),(1153.19,600.74),(1383.50,533.58),(1383.50,530.42),(1425.50,530.42),(1425.50,942.18),(772.37,942.18)], (0,1), 942.18, 33.03),
    ('central gable south', [(772.37,942.18),(1425.50,942.18),(1425.50,1036.67),(1413.50,1036.67),(1413.50,1097.42),(1399.25,1097.42),(1399.25,1091.42),(1219.25,1091.42),(1219.25,1163.42),(772.37,1163.42)], (0,-1), 942.18, 33.03),
    # A3 front path 3596 and A4 right path 2769 independently put this
    # ridge 522.14 pt above FFE, not 31.03 ft (the next gable).
    ('east gable north', [(1425.50,780.92),(1791.50,780.92),(1791.50,1008.17),(1425.50,1008.17)], (0,1), 1008.17, (691.76-169.62)/18),
    ('east gable south', [(1425.50,1008.17),(1791.50,1008.17),(1791.50,1235.42),(1399.25,1235.42),(1399.25,1097.42),(1413.50,1097.42),(1413.50,1036.67),(1425.50,1036.67)], (0,-1), 1008.17, (691.76-169.62)/18),
    ('master gable west', [(858.50,381.92),(1033.25,381.92),(1033.25,720.55),(1006.62,693.92),(933.50,693.92),(858.50,404.58)], (1,0),1033.25,31.10),
    ('master gable east', [(1033.25,381.92),(1153.19,381.92),(1153.19,600.74),(1033.25,720.55)], (-1,0),1033.25,31.10),
    ('master pitch break', [(1153.19,381.92),(1383.50,381.92),(1383.50,533.58),(1153.19,600.74)], (-3.5/12,0),1153.19,24.436),
)
