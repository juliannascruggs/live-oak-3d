"""Fail closed where the owner's acceptance matrix lacks editor-scene coverage."""
import json
from pathlib import Path

MATRIX = Path(__file__).resolve().parents[2] / 'tests/liveoak_acceptance.json'

# A predicate contributes only when it tests the correction, not just the
# presence of an object with the right name. Keep the registry explicit.
EDITOR_CHECKS = {
    1: ('northOpen',),
}


def check_owner_corrections(results):
    missing, failed = [], []
    for row in json.loads(MATRIX.read_text()):
        number = row['id']
        predicates = EDITOR_CHECKS.get(number)
        if not predicates:
            missing.append(number)
        elif not all(results.get(key, {}).get('pass') is True for key in predicates):
            failed.append(number)
    if missing or failed:
        raise SystemExit(f'FAIL R21 owner acceptance: failed {failed}; not fully covered by editor checks {missing}')
    print('PASS R21: every owner correction passed on the editor')
