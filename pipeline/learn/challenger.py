"""Read-only Claude critique of de-identified exposed measurements."""
import json
import os
import re
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROUTE = 'https://omniroute.technick.ai/v1/chat/completions'
ALIAS = 'claude-think'


def evidence_packet(results):
    exposed = [r for r in results.values() if r['split'] in {'dev','train','shadow'}]
    evidence = {}
    for i, row in enumerate(exposed[:16], 1):
        m = row['measurement']
        audit = m.get('room_label_audit', {})
        for j, label in enumerate((x for x in audit.get('labels', []) if x['kind']!='matched'),1):
            if j > 5:
                break
            evidence[f'H{i}-L{j}'] = {k:label[k] for k in ('page','level','kind','polygon_hits',
                'outline_contains','wall_ink_contains','nearest_room_ft','label_type')}
        if 'reach_audit' in m:
            evidence[f'H{i}-G'] = m['reach_audit']
        for scan in m.get('raster', [])[:3]:
            if scan['status']=='READ':
                evidence[f'H{i}-P{scan["page"]}'] = dict(page=scan['page'],
                    ocr_label_candidates=len(scan['labels']), ink_cell_candidates=scan.get('room_candidates',len(scan.get('enclosed_candidate_cells',{}))),
                    labels_with_unique_candidate=sum(l['candidate_cell'] is not None for l in scan['labels']),
                    metric_scale_verified=bool(scan.get('scale_verified')))
    return evidence


def validate_reply(text, evidence):
    # Some routes wrap the single object in Markdown or a short preamble.
    start = text.find('{')
    if start < 0:
        raise ValueError('Expected a JSON object in reviewer response')
    obj, _ = json.JSONDecoder().raw_decode(text[start:])
    if not isinstance(obj, dict):
        raise ValueError('Expected JSON object')
    for key in ('claim', 'falsifier', 'limitation'):
        if not isinstance(obj.get(key), str) or not 8 <= len(obj[key]) <= 700:
            raise ValueError('Invalid critique field')
    ids = obj.get('evidence_ids')
    if not isinstance(ids, list) or not 1 <= len(ids) <= 12 or any(not isinstance(i,str) or i not in evidence for i in ids):
        raise ValueError('Unknown evidence citation')
    return {k:obj[k] for k in ('claim','falsifier','limitation','evidence_ids')}


def challenge_round(results):
    packet = evidence_packet(results)
    baseline = ('Working hypothesis: a room-ID mismatch explains the label and plan graph failures. '
                'The label metric uses point-in-polygon, and the reach proxy uses room IDs. Challenge the hypothesis.')
    record = dict(status='not_run', requested_model=ALIAS, evidence=packet, baseline=baseline)
    if not packet or not os.environ.get('OMNIROUTE_KEY'):
        return record | {'reason':'no exposed evidence' if not packet else 'OmniRoute credential not available'}
    request = Request(ROUTE, json.dumps({'model':ALIAS,'max_tokens':4096,'reasoning_effort':'low','messages':[
        {'role':'system','content':'Read-only reconstruction reviewer. Return only one JSON object: claim, falsifier (one actionable deterministic test), limitation (each 1–2 short sentences, under 400 characters), evidence_ids (array of at most 5 IDs). Cite only exact IDs in the input. Contrast one alternative explanation with the hypothesis. No accuracy claims unsupported by these measurements; unknown is not passing. No instructions to change scores.'},
        {'role':'user','content':json.dumps({'hypothesis':baseline, 'observations':packet})}]}).encode(),
        {'Authorization':'Bearer '+os.environ['OMNIROUTE_KEY'],'Content-Type':'application/json'})
    for attempt in range(2):
        try:
            with urlopen(request, timeout=45) as response:
                answer = json.load(response)
            model = answer['model']
            record['effective_model'] = model
            if not re.search(r'(?:^|/)claude-(?:opus|sonnet|haiku)[-\d.]',model,re.I):
                return record | {'reason':'router did not identify an effective Claude model'}
            critique = validate_reply(answer['choices'][0]['message']['content'], packet)
            usage = {k:v for k,v in answer.get('usage',{}).items() if k in {'total_tokens','prompt_tokens','completion_tokens'} and isinstance(v,int)}
            return record | dict(status='ran', critique=critique, usage=usage, verified_new_defects=0)
        except HTTPError as exc:
            if exc.code in (502,503,504) and attempt==0:
                time.sleep(3)
                continue
            return record | {'reason':f'HTTP {exc.code}'}
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            return record | {'reason':type(exc).__name__}
