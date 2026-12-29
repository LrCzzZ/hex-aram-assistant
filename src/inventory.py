"""Local-player inventory snapshots. Do not retain identities, scores or other players."""
from dataclasses import dataclass
import threading
import time
import vision
import routes

UPGRADES={'3040':'3003','3042':'3004','3121':'3119'}


@dataclass(frozen=True)
class Snapshot:
    hero: str
    items: tuple
    seconds: float
    outcome: str


def decode(data,heroes,rows):
    hero=vision.player_id(data,heroes,rows)
    if not hero:
        return None
    me=data['activePlayer']
    for field in ('riotId','summonerName','riotIdGameName'):
        matches=[p for p in data['allPlayers'] if me.get(field) and p.get(field)==me[field]]
        if len(matches)==1:
            raw=tuple(str(int(i['itemID'])) for i in matches[0].get('items',[]) if i.get('count',1)>0)
            results=[e.get('Result') for e in data.get('events',{}).get('Events',[]) if e.get('EventName')=='GameEnd']
            outcome=results[-1] if results and results[-1] in ('Win','Lose') else ''
            return Snapshot(hero,tuple(UPGRADES.get(k,k) for k in raw),float(data['gameData']['gameTime']),outcome)


class Poller:
    def __init__(self):
        self.latest=None
        self.next=0
        self.thread=None

    def poll(self,app,game,hero,now):
        if now>=self.next and not (self.thread and self.thread.is_alive()):
            self.next=now+1.5
            def task():
                try:
                    data=vision.live_data()
                    state=decode(data,app.h,app.rows) if data else None
                    self.latest=(game.handle,time.monotonic(),state)
                except Exception:
                    self.latest=None
            self.thread=threading.Thread(target=task,daemon=True)
            self.thread.start()
        item=self.latest
        if item:
            handle,stamp,state=item
            if game.handle==handle and now-stamp<4 and state and state.hero==hero:
                return state


def component(k,target,items):
    queue=[k]
    visited=set()
    while queue:
        node=queue.pop()
        if node==target:
            return True
        if node not in visited:
            visited.add(node)
            queue.extend(items.get(node,{}).get('into',[]))
    return False


def track(row,bought,items):
    got=set(bought)
    boot=next((k for k in bought if k in routes.BOOTS),None)
    display=[boot if boot and k in routes.BOOTS else k for k in row['items']]
    done=got.intersection(display)
    blocked={k for k in display if k not in done and any(
        k in g and got&g for g in routes.GROUPS)}
    parts={k for k in display if k not in done|blocked and any(
        component(part,k,items) for part in got)}
    todo=[k for k in display if k not in done|blocked]
    priority=4*len(done)+len(parts)-8*len(blocked)
    return dict(row,display=display,done=done,blocked=blocked,parts=parts,priority=priority,
                next=todo[0] if todo else None)
