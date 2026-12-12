"""R40: audit world-space exterior aperture meshes against original DXF marks."""
import math

TOLERANCE_IN = 2


def check(source, floors, plan, photo_coverage=None, landmarks=None, *, permit=None):
    report = {}
    used = set()
    accepted = set()
    for floor, (objects, story) in enumerate(zip(floors, plan['floors'], strict=True)):
        outline = story['outline']
        for j, a in enumerate(outline):
            if not story['facadeDepths'][j]:
                continue
            wall = f'Facade {j+1}'
            measured = story['openings'].get(str(j), [])
            b = outline[(j+1) % len(outline)]
            length = math.dist(a,b)
            u,v = ((y-x)/length for x,y in zip(a,b))
            def station(x,z): return 12*((x-a[0])*u+(z-a[1])*v)
            def normal(x,z): return 12*((x-a[0])*v-(z-a[1])*u)
            depth = story['facadeDepths'][j]*12
            expected, installed, issues, photo_only, permit_ids = {}, [], [], [], set()
            for p in measured:
                try:
                    marks = p['planMarks']
                    if p.get('source') == 'Permit plan':
                        key = p['id']
                        evidence = (permit or {}).get(key, {})
                        if (marks or evidence.get('citationVerified') is not True
                                or (evidence.get('floor'), evidence.get('wall')) != (floor, j)):
                            raise ValueError('missing or wrong-wall permit-plan citation')
                        span = evidence.get('span')
                        if len(set(evidence.get('confirmedPhotos', []))) < 2:
                            issues.append(f'{key}: fewer than two independently confirmed permit-window photo views')
                        if (not isinstance(span, (list, tuple)) or len(span) != 2
                                or not all(type(x) in (int, float) and math.isfinite(x) for x in span)
                                or not -.03 <= span[0] < span[1] <= length*12+.03):
                            raise ValueError('no independently registered permit jamb span')
                        expected[key] = (*span, [])
                        permit_ids.add(key)
                        continue
                    if len(marks)!=2 or len(set(marks))!=2:
                        raise ValueError('expected two independent marks')
                    raw = [source.line(h,floor) for h in marks]
                    if any(not -.03<=normal(*pt)<=depth+.03 for line in raw for pt in line):
                        raise ValueError('DXF marks outside wall band')
                    stations = [[station(*pt) for pt in line] for line in raw]
                    lo,hi = min(map(min,stations)),max(map(max,stations))
                    is_span = all(abs(min(s)-lo)<.03 and abs(max(s)-hi)<.03 for s in stations)
                    is_jamb = all(abs(s[0]-s[1])<.03 for s in stations)
                    if not (is_span or is_jamb) or not -.03<=lo<hi<=length*12+.03:
                        raise ValueError('invalid jamb span')
                    expected[p['id']] = (lo,hi,marks)
                except (AttributeError, KeyError, ValueError, TypeError) as exc:
                    issues.append(f"{p['id']}: {exc}")
            for mesh in (o for o in objects if o['kind']=='glazing' and o.get('facadeWall')==wall):
                id_ = mesh.get('openingId')
                ids = mesh.get('planIds') or []
                if not ids and mesh.get("openingSource")=="photo-landmark":
                    if id_==mesh.get("factId") and id_ not in accepted and (landmarks or {}).get(id_, {}).get("pass") is True:
                        accepted.add(id_)
                        photo_only.append(id_)
                    else:
                        issues.append(f"{id_}: unverified or duplicate photo landmark")
                    continue
                if not ids or id_!=ids[0] or any(key not in expected for key in ids) or len(set(ids))!=len(ids) or used.intersection(ids):
                    issues.append(f'{id_}: missing, duplicate or wrong-wall plan provenance')
                    continue
                is_permit = bool(permit_ids.intersection(ids))
                if is_permit and (len(ids) != 1 or mesh.get('openingSource') != 'Permit plan'):
                    issues.append(f'{id_}: invalid permit opening provenance')
                    continue
                used.update(ids)
                spans = [expected[key] for key in ids]
                if any(abs(left[1]-right[0])>.03 for left,right in zip(spans,spans[1:])):
                    issues.append(f'{id_}: combined opening bridges noncontiguous spans')
                start,end = spans[0][0],spans[-1][1]
                vertices = mesh['pts']
                lo,hi = min(station(x,z) for x,_,z in vertices),max(station(x,z) for x,_,z in vertices)
                err = (abs(lo-start),abs((hi-lo)-(end-start)))
                if max(err)>TOLERANCE_IN:
                    issues.append(f'{id_}: position/width exceeds {TOLERANCE_IN} in')
                if any(not -2<=normal(x,z)<=depth+2 for x,_,z in vertices):
                    issues.append(f'{id_}: mesh outside measured wall band')
                installed.append(dict(id=id_, source='Permit plan' if is_permit else 'FPG DXF',
                                      plan=[round(start,3),round(end-start,3)],
                                      model=[round(lo,3),round(hi-lo,3)], errorIn=[round(x,5) for x in err]))
            wall_key = f'{floor+1}:{j+1}'
            coverage = (photo_coverage or {}).get(wall_key, {})
            reviewed = set(coverage.get('photos', []))
            omitted = []
            for key,(lo,hi,marks) in expected.items():
                if key in used:
                    continue
                denials = {p for o in objects if o['kind']=='blind' and o.get('facadeWall')==wall
                           and o.get('openingId')==key for p in (o.get('deniedBy') or [])}
                if key in permit_ids:
                    issues.append(f'{key}: cited permit opening missing from scene')
                elif photo_coverage is not None and len(reviewed & denials)<2:
                    issues.append(f'{key}: measured opening missing without two reviewed denial photos')
                omitted.append(dict(id=key,marks=marks,plan=[round(lo,3),round(hi-lo,3)],
                                    deniedBy=sorted(reviewed & denials)))
            report[wall_key] = dict(issues=issues,installed=installed,notModeled=omitted,photoLandmarks=photo_only)
    count = sum(len(w['installed']) for w in report.values())
    actual = sum(o['kind']=='glazing' for floor in floors for o in floor)
    return dict(pass_=actual>0 and count+len(accepted)==actual and not any(w['issues'] for w in report.values()),
                audited=count, actual=actual, walls=report)
