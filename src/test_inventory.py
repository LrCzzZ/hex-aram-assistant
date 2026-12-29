import json
from types import SimpleNamespace
import engine,inventory,routes

m,h,a,stats,builds,items=engine.read()
rows=json.loads((engine.DATA/'sites.json').read_bytes())['rows']
app=SimpleNamespace(m=m,h=h,items=items,builds=builds)
payload=dict(activePlayer={'riotId':'me'},allPlayers=[
    dict(riotId='other',championName='亚索',items=[{'itemID':3031}]),
    dict(riotId='me',championName='亚索',items=[{'itemID':3032},{'itemID':3111}])],
    gameData=dict(gameTime=12))
snapshot=inventory.decode(payload,h,rows)
assert snapshot.items==('3032','3111') and snapshot.hero=='157'
row=routes.plans(app,'157')[0]
result=inventory.track(row,snapshot.items,items)
assert result['next']=='123430'
assert result['display'][3]=='3111' and '3111' in result['done']
assert inventory.track(row,(),items)['next']=='3032'
assert inventory.component('1036','3032',items)
assert '3033' in inventory.track({'items':['3033']},['3036'],items)['blocked']
assert inventory.track(row,row['items'],items)['next'] is None
payload['activePlayer']={}
assert not inventory.decode(payload,h,rows)
print('Inventory isolation, purchases, sale, boots, components and conflicts OK')
