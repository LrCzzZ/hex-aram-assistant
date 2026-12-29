from types import SimpleNamespace
import engine,routes
from collections import Counter
import gear

m,h,a,stats,builds,items=engine.read()
app=SimpleNamespace(m=m,h=h,items=items,builds=builds)
counts=Counter()
for key in h:
    rows=routes.plans(app,key)
    counts[len(rows)]+=1
    assert len(set(frozenset(row['items']) for row in rows))==len(rows)
    assert all(len(row['items'])==6 and routes.legal(row['items'],key,routes.index()['heroes'][key]['range']) for row in rows)
    assert all(gear.icon(k) for row in rows for k in row['items'])
print('Counts',counts)
assert len(routes.plans(app,'157'))==3
assert routes.plans(app,'157')[0]['games']==91623
assert not routes.legal(['3111','3158'],'157',175)
assert not routes.legal(['3033','3036'],'157',175)
assert not routes.legal(['3111'],'69',500)
assert routes.score(650,1000,.25,.5)>routes.score(650,1000,.1,.5)
assert routes.score(650,1000,.25,.5)>routes.score(600,1000,.25,.5)
app.a=a
boost,note=routes.synergy(app,'157',('3081',),())
assert '命运首件' in note and '3032' in boost
assert not routes.synergy(app,'157',('3081',),('3032',))[0]
boost,note=routes.synergy(app,'157',('1336',),())
assert '无尽之刃' in note and boost['3031']==12
for key in h:
    boost,note=routes.synergy(app,key,('3081','1336','1041'),())
    assert len(routes.plans(app,key,boost))==3
assert routes.synergy(app,'157',(),())==({},'')
m['patch']='unknown'
assert not routes.plans(app,'157')
assert gear.render(app,'157',gear.DEFAULT,False) is not None
