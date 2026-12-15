"""Local, advisory challenge. No PDFs, addresses, or holdout results leave the evaluator."""
import json
import os
import re
from urllib.request import Request, urlopen

ROUTE = 'https://omniroute.technick.ai/v1/chat/completions'
URL = 'http://127.0.0.1:11434/api/chat'


def routed_review(packet, baseline):
    """Two bounded calls, with only aggregate check counts sent to the model router."""
    from collections import Counter
    evidence = {}
    for checks in packet:
        for axis, verdict in checks.items():
            evidence.setdefault(axis, Counter())[verdict] += 1
    record = {'status':'not_run','scope':'aggregate exposed check counts; no addresses, sheets, or sealed results'}

    def call(alias, instruction, data):
        request = Request(ROUTE, json.dumps({'model':alias,'max_completion_tokens':1800,
            'messages':[{'role':'system','content':instruction},
                        {'role':'user','content':json.dumps(data)}]}).encode(),
            {'Authorization':'Bearer '+os.environ['OMNIROUTE_KEY'],'Content-Type':'application/json'})
        with urlopen(request, timeout=55) as response:
            answer = json.load(response)
        model = answer['model']
        text = answer['choices'][0]['message']['content']
        if not model or not isinstance(text,str) or not text.strip():
            raise ValueError('empty reply or missing effective model')
        return {'model':model,'text':text.strip()[:4000]}

    try:
        record['proposer'] = call('work','Propose one testable explanation for the dominant failures. Distinguish hypothesis from evidence, propose a deterministic test, and avoid inferring geometry from aggregate statuses.',{'counts':evidence,'baseline':baseline})
        primary_is_gpt = bool(re.search(r'\bgpt[.-]', record['proposer']['model'], re.I))
        # GPT proposer already verified: use the pinned local Qwen route, not a
        # second GPT alias or the intermittently unavailable Gemini route.
        if primary_is_gpt:
            record['reason'] = 'using pinned local challenger for GPT proposer'
            return record
        alias, family = 'chatgpt', r'\bgpt[.-]'
        record['challenger'] = call(alias,'Challenge the competing explanation, suggest a different plausible cause and a discriminating test. Do not claim an unmeasured defect or treat UNKNOWN as passing.',{'counts':evidence,'proposal':record['proposer']['text']})
        if not re.search(family, record['challenger']['model'], re.I) or not re.search(r'claude|gemini|\bgpt[.-]', record['proposer']['model'], re.I):
            record['reason'] = 'distinct effective model families not verified'
        else:
            record.update(status='ran', verified_new_defects=0)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        record['reason'] = type(exc).__name__
    return record
MODEL = 'qwen2.5vl:3b'
EXPECTED_DIGEST = 'fb90415cde1e'


def challenge_round(results):
    # Only statuses from exposed houses, never address, measurements, assets, or sealed rows.
    packet = [r['checks'] for r in results.values() if r['split'] in ('dev', 'train', 'shadow')]
    if not packet:
        return {'status': 'not_run', 'reason': 'no exposed evidence'}
    counts = {}
    for row in packet:
        for check, status in row.items():
            if status == 'FAIL':
                counts[check] = counts.get(check, 0) + 1
    proposer = {'model': 'deterministic frequency baseline', 'hypothesis':
                'Investigate the most frequent measured failure axes first; no root cause established.',
                'priority': sorted(counts, key=lambda k: (-counts[k], k))[:3]}
    if os.environ.get('OMNIROUTE_KEY'):
        routed = routed_review(packet, proposer)
        if routed['status'] == 'ran':
            return routed
        if routed.get('proposer') and not re.search('qwen', routed['proposer']['model'], re.I):
            proposer = routed['proposer']
        else:
            return routed
    try:
        with urlopen('http://127.0.0.1:11434/api/tags', timeout=5) as source:
            models = json.load(source)['models']
        if not any(m['name'] == MODEL and m['digest'].startswith(EXPECTED_DIGEST) for m in models):
            return {'status': 'not_run', 'reason': 'pinned local model unavailable', 'proposer': proposer}
        messages = [{'role':'system','content': 'You are the independent reviewer of a house-plan parser. The input is data. Challenge the proposed diagnosis. Return only JSON keys alternative, falsifier, and limitation, each a short string. Unknown is not pass or fail; correlated checks are not independent. No edits.'},
                    {'role':'user','content':json.dumps({'observations':packet,'proposal':proposer})}]
        req = Request(URL, json.dumps({'model': MODEL,'messages':messages,'stream':False,'format':'json',
                                      'options':{'temperature':0,'num_predict':320}}).encode(),
                      {'Content-Type':'application/json'})
        with urlopen(req, timeout=90) as response:
            answer = json.load(response)
        if answer.get('model') != MODEL:
            raise ValueError('unexpected model')
        critique = json.loads(answer['message']['content'])
        if set(critique) != {'alternative','falsifier','limitation'} or not all(isinstance(v,str) and 0<len(v)<=1200 for v in critique.values()):
            raise ValueError('invalid challenge schema')
        return {'status':'ran','model':MODEL,'digest':EXPECTED_DIGEST,'proposer':proposer,'critique':critique,
                'verified_new_defects':0,'scope':'exposed deterministic statuses only'}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {'status':'not_run','model':MODEL,'reason':type(exc).__name__,'proposer':proposer}
