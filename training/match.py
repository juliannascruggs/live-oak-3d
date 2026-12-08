import csv,json,re
def norm(a):
    a=a.upper().split(',')[0]
    a=re.sub(r'[.#]','',a)
    a=re.sub(r'\b(UNIT|APT|STE)\b.*','',a)
    S={'STREET':'ST','AVENUE':'AVE','ROAD':'RD','DRIVE':'DR','LANE':'LN','BOULEVARD':'BLVD','COURT':'CT','CIRCLE':'CIR','PLACE':'PL','TRAIL':'TRL','NORTH':'N','SOUTH':'S','EAST':'E','WEST':'W','PARKWAY':'PKWY','TERRACE':'TER'}
    t=[S.get(w,w) for w in a.split()]
    return ' '.join(t)
P={}
for r in csv.DictReader(open('candidates.csv')):
    if '101 Single' in r['permit_class'] or '103 Two' in r['permit_class']:
        P.setdefault(norm(r['original_address1']),[]).append(r)
L=json.load(open('listings_raw.json'))
seen={};
for l in L:
    ad=l.get('full_street_line') or l.get('street')
    if not ad: continue
    k=norm(str(ad))
    if k in P:
        ph=[p for p in re.split(r',\s*(?=http)',str(l.get('alt_photos') or '')) if p.startswith('http')]
        if l.get('primary_photo') and l['primary_photo'] not in ph: ph.insert(0,l['primary_photo'])
        c=len(ph)
        if k in seen and seen[k]['photo_count']>=c: continue
        p=sorted(P[k],key=lambda r:r['issue_date'])[-1]
        seen[k]=dict(address=ad,zip=l.get('zip_code'),permit_number=p['permit_number'],permit_issue_date=p['issue_date'][:10],permit_sqft=p['total_new_add_sqft'],year_built=l.get('year_built'),sqft=l.get('sqft'),photo_count=c,status=l.get('status'),listing_url=l.get('property_url'),photos='|'.join(ph))
rows=sorted(seen.values(),key=lambda r:(-r['photo_count'],r['permit_issue_date']))
w=csv.DictWriter(open('matched.csv','w',newline=''),list(rows[0]));w.writeheader();w.writerows(rows)
print(len(L),len(P),len(rows))
for r in rows[:12]:print({k:v for k,v in r.items() if k!='photos'})
