import sys; sys.path.insert(0,'/Users/julianna/.hermes/cache/scratch/de-house-concepts/pipeline')
from public_terrain import Jobs
j=Jobs()
t1,_=j.admit('1.1.1.1','a',0); j.finish(t1,{'state':'ready'},0)      # ready, lives 1800s
t2,_=j.admit('1.1.1.2','b',1); j.finish(t2,{'state':'failed'},1)     # failed, lives 10s
t3,new=j.admit('1.1.1.3','b',100)                                     # retry after 99s
assert new is True and t3!=t2, f"stale failed lookup reused: {t3==t2} new={new}"
assert j.get(t3,100)=={'state':'finding'}
print("PASS")
