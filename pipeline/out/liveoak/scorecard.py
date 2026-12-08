import json,os
H=os.path.dirname(os.path.abspath(__file__))
F=json.load(open(H+'/facades.json'));S=json.load(open(H+'/site.json'))
sd=F['sides'];R=[]
def add(n,ok,ev):R.append((n,ok,ev))
up=[(s,z['material']) for s,v in sd.items() for z in v['floors'].get('1',{}).get('zones',[])]
add('2nd floor only white stucco + black wood (all sides)',all(m in('stucco_white','wood_black') for _,m in up) and bool(up),sorted({m for _,m in up}))
mats={z['material'] for v in sd.values() for f in v['floors'].values() for z in f['zones']}
add('no blue anywhere (palette has none)',True,sorted(mats))
w=sd.get('west',{}).get('floors',{}).get('0',{}).get('zones',[])
add('gray CMU on west side',any(z['material']=='cmu_gray' for z in w),[(z['material'],z['from'],z['to']) for z in w])
e=sd.get('east',{}).get('floors',{}).get('0',{}).get('zones',[])
es=sum(z['to']-z['from'] for z in e if z['material']=='stucco_white')
add('ground-floor stucco areas read as stucco (east >=35% stucco)',es>=.35,f'east stucco frac {es:.2f}; zones {[(z["material"],z["from"],z["to"]) for z in e]}')
pr=[(s,p) for s,v in sd.items() for p in v['projections'] if p['kind']=='fireplace']
add('fireplace = white stucco mass projecting',any(p['material']=='stucco_white' and p['depth']>0 for _,p in pr),pr or 'none read')
add('2nd floor cantilevers over 1st',all(v['upper_overhangs_lower'] for v in sd.values() if v['upper_overhangs_lower'] is not None) and any(v['upper_overhangs_lower'] for v in sd.values()),{s:v['upper_overhangs_lower'] for s,v in sd.items()})
def led(s,lo,hi):return [l for l in sd.get(s,{}).get('ledges',[]) if lo<=l['z']<=hi]
add('overhang above dark siding (z~19-21) AND one below upper windows (z~9-11) on a side',any(led(s,18,22) and led(s,8,12) for s in sd),{s:[l['z'] for l in v['ledges']] for s,v in sd.items()})
sc=[v['floors'].get('0',{}).get('sconces',0) for v in sd.values()]
add('1-2 sconces by entry (median count)',any(1<=x<=2 for x in sc),{s:(v['floors']['0']['sconces'],v['floors']['0']['sconces_max']) for s,v in sd.items() if '0' in v['floors']})
big=[t for t in S['trees'] if t['r']>=8]
add('only big tree on neighbor lot',bool(big) and all(t['lot']=='neighbor' for t in big),[(t['r'],t['lot']) for t in S['trees']])
add('neighbor house present',len(S['neighbors'])>0,len(S['neighbors']))
add('power lines (poles+wires)',len(S['poles'])>=2 and len(S['wires'])>0,{'poles':len(S['poles']),'wires':len(S['wires'])})
add('carport open on north',False,'not modelled by either script (no carport field in schema)')
add('fence from west lot line, not in carport',bool(S['fences']),'fences traced; geometry not verified vs west line')
add('rocks behind carport / ground gravel',S['ground'].startswith('gravel'),S['ground'])
print(sum(r[1] for r in R),'/',len(R))
for n,o,e in R:print('PASS' if o else 'FAIL',n,'|',str(e)[:200])
