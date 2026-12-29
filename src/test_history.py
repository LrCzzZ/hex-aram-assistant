import tempfile
from pathlib import Path
from types import SimpleNamespace
import history,combos,vision,hud,engine
import live


def play(handle,hero='157',patch='16.24',keys=('3081','3173','3132')):
    ledger=combos.Records()
    ledger.enter((handle,(patch,hero)))
    for k in keys:
        ledger.remember(k)
    return ledger


with tempfile.TemporaryDirectory() as d:
    directory=Path(d)
    journal=history.History(directory)
    journal.sync(play(1),'Win')
    assert not list(directory.iterdir())
    journal.toggle(True)
    assert history.History(directory).enabled
    for i in range(10):
        rec=play(i)
        journal.sync(rec)
        journal.sync(rec,'Win' if i<7 else 'Lose')
        journal.sync(rec,'Win' if i<7 else 'Lose')
    assert len(journal.recent())==10
    journal.sync(play(10,'99'),'Win')
    journal.sync(play(11,patch='16.25'),'Win')
    journal.sync(play(12,keys=('3173','3081','3132')),'Win')
    unsure=play(13)
    unsure.inferred.add('3081')
    journal.sync(unsure,'Win')
    record=journal.token
    journal.sync(play(14))
    now=play(15,keys=('3081','3173'))
    journal.sync(now)
    cards=tuple(vision.Card(k) for k in ('3132','1077','1006'))
    assert '70.0%' in journal.details(now,cards)[0]
    journal.complete(record,'Lose')
    assert '7/11' in journal.details(now,cards)[0]
    m,h,a,stats,builds,items=engine.read()
    app=SimpleNamespace(h=h,a=a,stats=stats,builds=builds,items=items,rows={})
    layer,x,y=hud.layout(app,'157',cards,1920,1080,context=('已确认',(),None),
                         local=journal.details(now,cards))
    assert layer.height>200 and x>=0 and y>=0
    rec=play(21,keys=('3081',))
    journal.sync(rec)
    token=journal.token
    class Flag:
        def set(self,value):
            self.active=value
        def configure(self,**kw):
            pass
    ui=SimpleNamespace(history=journal,ledger=rec,reset=lambda:None,**{
        k:Flag() for k in ('gray','pair_enabled','pair_rank','auto_record','gear_enabled',
                           'inventory_enabled','synergy_enabled','record_label')})
    live.Live.classic(ui)
    assert not journal.enabled
    ui.pair_enabled.set(True)
    journal.toggle(True)
    journal.sync(rec)
    assert journal.token==token and rec.owned==['3081']
    assert journal.recent()[0][4]=='["3081"]'
    rec.remember('3173')
    journal.sync(rec)
    assert journal.recent()[0][0]==token and journal.recent()[0][4]=='["3081", "3173"]'
    journal.toggle(False)
    assert not journal.details(now,cards)
    assert not history.History(directory).enabled
print('History: opt-in, idempotence, pending results, isolated versions, ordered prefix and HUD passed')
