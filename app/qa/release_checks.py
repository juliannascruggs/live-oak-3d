"""Fail closed where the owner's acceptance matrix lacks editor-scene coverage."""
import json
from pathlib import Path

MATRIX = Path(__file__).resolve().parents[2] / 'tests/liveoak_acceptance.json'

# A predicate contributes only when it tests the correction, not just the
# presence of an object with the right name. Keep the registry explicit.
EDITOR_CHECKS = {
    1: ('northOpen',),
    2: ('carportFence',),
    3: ('carportBearing',),
    4: ('carportCornerPost',),
    5: ('entryNoPost',),
    6: ('gradedRoute',),
    7: ('windowLeftOfEntry',),
    8: ('twoFrontLedges',),
    9: ('entrySconces',),
    10: ('photo3WindowsCanopies',),
    11: ('upperMaterials', 'noBlueExterior', 'facadeFinishZones'),
    12: ('cantileverAndFlush',),
    13: ('kitchenFit',),
    14: ('stairCirculation', 'stairClearance'),
    15: ('groundBedroomSuite',),
    16: ('powderAndCoat', 'roomReachability'),
    17: ('livingFit',),
    18: ('upperRoomLayout',),
    19: ('upperRoomDoors',),
    20: ('primaryPartitionsClear',),
    21: ('laundryFit',),
    22: ('primaryFurniture', 'primaryDeskConstruction', 'primaryFurniturePhoto'),
    23: ('upperBathFit', 'upperBathPlacement'),
}


# Necessary plan evidence is checked even when the full owner predicate still
# lacks room semantics or fixture/location coverage. It cannot clear those rows.
PLAN_PREREQUISITES = {
    13: ('planWalls',),
    14: ('planStairs', 'R20'),
    15: ('planDoors', 'R19'),
    16: ('planDoors', 'planStairs', 'R19'),
    18: ('planWalls', 'planDoors'),
    19: ('planDoors', 'R19'),
    20: ('planWalls',),
    21: ('planWalls', 'planDoors'),
}


def check_owner_corrections(results):
    missing, failed, failed_plan = [], [], []
    for row in json.loads(MATRIX.read_text()):
        number = row['id']
        if any(results.get(key, {}).get('pass') is not True
               for key in PLAN_PREREQUISITES.get(number, ())):
            failed_plan.append(number)
        predicates = EDITOR_CHECKS.get(number)
        if not predicates or any(key not in results for key in predicates):
            missing.append(number)
        if predicates and any(results[key].get('pass') is not True for key in predicates if key in results):
            failed.append(number)
        status = 'UNCOVERED' if number in missing else 'FAIL' if number in failed or number in failed_plan else 'PASS'
        print(f'Owner #{number}: {status} — {", ".join(predicates or ())}')
    if missing or failed or failed_plan:
        raise SystemExit(f'FAIL R21 owner acceptance: failed {failed}; failed plan prerequisites {failed_plan}; not fully covered by editor checks {missing}')
    print('PASS R21: every owner correction passed on the editor')
