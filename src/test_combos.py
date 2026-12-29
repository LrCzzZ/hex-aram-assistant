import unittest
from unittest.mock import patch
from types import SimpleNamespace
import combos,engine,vision,native


class Cases(unittest.TestCase):
    def test_parse(self):
        m,h,a,*_=engine.read()
        page='游戏版本: v16.24" 海克斯组合 class="detail-list-row" augment-combination-entry'
        page+='<strong>秘术冲拳</strong><strong>弹跳蜜蜂</strong><strong>77.3%</strong></div>'
        pairs=combos.parse(page,'16.24',a)
        self.assertEqual(combos.lookup(pairs,['3048'],'1058'),[('3048',77.3)])
        self.assertFalse(combos.parse(page,'16.25',a))
        self.assertFalse(combos.parse('broken','16.24',a))
        self.assertFalse(combos.lookup(pairs,['3048'],'3132'))

    def test_confirmation(self):
        rec=combos.Records()
        game=native.Window(1,0,0,1920,1080)
        cards=tuple(vision.Card(str(n)) for n in range(3))
        rec.click((960,450),game,vision.Layout(),cards,1)
        rec.observe((),1.2)
        self.assertFalse(rec.owned)
        rec.observe(cards[::-1],1.7)
        self.assertFalse(rec.owned)
        rec.click((960,450),game,vision.Layout(),cards,2)
        rec.observe((),2.2)
        rec.observe((),2.7)
        self.assertEqual(rec.owned,['1'])
        self.assertEqual(rec.inferred,{'1'})

    def test_sessions(self):
        m,h,a,*_=engine.read()
        app=SimpleNamespace(m=m,a=a,rows={})
        game=SimpleNamespace(handle=123)
        r=combos.Records()
        offer=(vision.Card('3048'),vision.Card('1058',fuzzy=True))
        with patch.object(native,'key_down',return_value=0):
            r.update(app,game,'157',offer,1)
            self.assertFalse(r.owned)
        with patch.object(native,'key_down',side_effect=lambda k:32768 if k in (17,18,49,50) else 0):
            r.update(app,game,'157',(),2)
            self.assertEqual(r.owned,['3048'])
            r.update(app,game,'99',(),3)
            self.assertFalse(r.owned)


if __name__=='__main__':
    unittest.main()
