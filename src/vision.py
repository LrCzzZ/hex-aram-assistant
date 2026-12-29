"""Frame-local title recognition and read-only local player lookup."""
import http.client
import json
import ssl
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

from PIL import Image


def clean(s):
    return ''.join(c for c in unicodedata.normalize('NFKC', s).lower() if c.isalnum())


def player_id(payload, heroes, rows):
    """Only accept the active player. Never select the first member of a team."""
    me = payload.get('activePlayer') or {}
    players = payload.get('allPlayers') or []
    for field in ('riotId', 'summonerName', 'riotIdGameName'):
        name = me.get(field)
        matches = [p for p in players if name and p.get(field) == name]
        if len(matches) != 1:
            continue
        p = matches[0]
        raw = clean(p.get('rawChampionName', '').split('_')[-1])
        translated = clean(p.get('championName', ''))
        slug = {'monkeyking': 'wukong', 'nunuwillump': 'nunu'}.get(raw, raw)
        for key, hero in heroes.items():
            names = {clean(hero['name']), clean(hero['title']), clean(rows.get(key, [''])[0])}
            names.discard('')
            if names.intersection([raw, slug, translated]):
                return key
        return None
    return None


def current_player(heroes, rows):
    try:
        data=live_data()
        return player_id(data,heroes,rows) if data else None
    except (TypeError,ValueError,AttributeError):
        return None


def live_data():
    # Riot's self-signed endpoint is accessed directly on loopback, no proxy or redirects.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    conn = http.client.HTTPSConnection('127.0.0.1', 2999, timeout=.55, context=context)
    try:
        conn.request('GET', '/liveclientdata/allgamedata')
        response = conn.getresponse()
        if response.status == 200:
            return json.loads(response.read(2_000_000))
    except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException):
        return None
    finally:
        conn.close()


@dataclass(frozen=True)
class Card:
    key: str = ''
    text: str = ''
    fuzzy: bool = False


@dataclass(frozen=True)
class Layout:
    level: float = .41
    step: float = .342
    offset: float = 0

    def __post_init__(self):
        if not (.26<=self.level<=.67 and .22<=self.step<=.49 and abs(self.offset)<=.2):
            raise ValueError('请点击最左和最右标题的文字中心，并检查卡片数量')

    def box(self,w,h):
        mid = round(w/2+self.offset*h)
        half = min(mid,w-mid,round(self.step*2*h))
        return mid-half,round(h*(self.level-.036)),mid+half,round(h*(self.level+.036))

    @classmethod
    def from_clicks(cls,w,h,count,left,right):
        if abs(right[1]-left[1]) > .042*h:
            raise ValueError('请点击同一行的标题')
        return cls((left[1]+right[1])/(2*h),(right[0]-left[0])/((count-1)*h),
                   (right[0]+left[0]-w)/(2*h))


class Names:
    def __init__(self, augments):
        self.index = {}
        for k, v in augments.items():
            self.index.setdefault(clean(v['name']), []).append(k)
        self.augments = augments

    def match(self, text):
        s = clean(text)
        if s in self.index:
            ids = self.index[s]
            if len(ids) == 1:
                return Card(ids[0], text)
            # Two different augments may differ only in punctuation.
            names = [k for k in ids if '!' in unicodedata.normalize('NFKC', text)
                     and '！' in self.augments[k]['name']]
            return Card(names[0] if len(names) == 1 else '', text)
        if not 4 <= len(s) <= 16:
            return Card(text=text)
        scores = sorted(((SequenceMatcher(None, s, n).ratio(), ids[0])
                         for n, ids in self.index.items()
                         if abs(len(n)-len(s)) <= 1 and len(ids)==1 and
                         len(set(n) & set(s)) >= 3), reverse=True)
        if scores and scores[0][0] >= .75 and (len(scores)<2 or scores[0][0]-scores[1][0] >= .09):
            return Card(scores[0][1], text, True)
        return Card(text=text)


class Reader:
    """A single worker owns the recognizer, shared by manual and live scans."""
    def __init__(self):
        self.local=None

    def close(self):
        self.local=None

    def words(self,gray):
        if self.local is None:
            from localocr import OfflineOCR
            self.local=OfflineOCR()
        return self.local.words(gray)

    def scan(self, band, height, names, layout=Layout()):
        # Normalize by client height, so wide monitors retain the same card spacing.
        scale = 1730 / height
        w = 4*round(band.width*scale/4)
        h = round(band.height*scale)
        gray = band.convert('L').resize((w,h), Image.Resampling.BICUBIC)
        if gray.getextrema()[1] < 105:
            return ()
        high_contrast = gray.point(lambda p: max(0, min(255, (p-65)*2)))
        words = self.words(high_contrast)
        cards = decode(words, w, h, names, layout.step)
        if (cards and all(c.key and not c.fuzzy for c in cards)) or not 3<=len(words)<=45:
            return cards
        # Small pale type can lose a stroke when thresholded. Try dark text at
        # another size, preserving the same coordinates and any exact readings.
        ww,hh = 4*round(w*.29),round(h*1.16)
        alt = gray.resize((ww,hh),Image.Resampling.LANCZOS).point(lambda p:255-p)
        retry = decode([(x*w/ww,y*h/hh,t) for x,y,t in self.words(alt)],w,h,names,layout.step)
        if not cards:
            return retry
        if len(retry)!=len(cards):
            return cards
        merged = tuple(b if not a.key or (a.fuzzy and b.key and not b.fuzzy) else a
                       for a,b in zip(cards,retry))
        ids = [c.key for c in merged if c.key]
        return merged if len(set(ids))==len(ids) else cards

    def screenshot(self, image, names, layout=Layout()):
        w,h = image.size
        if w < 640 or h < 360:
            raise ValueError('请选择完整的对局截图，至少 640 × 360')
        return self.scan(image.crop(layout.box(w,h)), h, names,layout)


def decode(words, width, height, names, step=.342):
    """Test centered 3 and 4 column layouts. Reject scattered HUD text."""
    best, strength = (), 0
    for count in (3,4):
        result = []
        for col in range(count):
            center = width/2 + (col-(count-1)/2)*step*1730
            region = sorted((x,t) for x,y,t in words
                            if abs(x-center)<.436*step*1730 and .18*height<y<.82*height)
            if not region or abs((region[0][0]+region[-1][0])/2-center) > 85:
                result.append(Card())
                continue
            result.append(names.match(''.join(t for x,t in region)))
        ids = [c.key for c in result if c.key]
        score = sum(1 if c.fuzzy else 3 for c in result if c.key)
        if len(set(ids)) >= 2 and len(set(ids))==len(ids) and score > strength:
            best, strength = tuple(result), score
    return best
