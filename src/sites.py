import re,html,json,transport
from engine import DATA,read
OP='https://op.gg/lol/modes/aram-mayhem'
AK='https://aramkit.cn/zh-CN/champions'
BR='https://op.gg/lol/modes/brawl'
def download(url):
    return transport.get(url).decode()

def words(s):
    return ' '.join(html.unescape(re.sub('<[^>]*>',' ',re.sub(r'<(script|style).*?</\1>','',s,flags=re.S))).split())

def parse(ak,op,br):
    t=words(ak)
    slugs=re.findall('href="/zh-CN/champions/(.*?)"',ak)
    rates=re.findall(r'#(\d+) (.*?) ([A-Z][+]?|S-) ([\d.]+)% 胜率',t)
    rows=re.findall(r'{"key":"([\w-]+)","name":".{1,65}?","image_url":"[^"]+","champion_id":(\d+),"id":\d+,"tier":(\d+),"rank":(\d+)',op.replace(chr(92),''))
    groups=re.findall('<ul class="grid w-full flex-1.*?</ul>',br)
    b={k:i for i,g in enumerate(groups,1) for k in re.findall('/lol/champions/([^/]+)/build',g)}
    assert len(rates)>150 and len(slugs)==2*len(rates) and len(rows)>150 and len(b)>150
    a={k:[int(n),float(w)] for k,(n,title,tier,w) in zip(slugs[len(rates):],rates)}
    out={i:[k,int(t),int(r),b.get(k),*a.get(k,[None,None])] for k,i,t,r in rows}
    return dict(rows=out,ak=re.search('数据版本 (.*?) · 数据更新于 (.*?) · 基于 ([0-9,]+)',t).groups(),
                op=re.search('Patch ([0-9.]+)',words(op))[1],br=re.search('Patch ([0-9.]+)',words(br))[1])
def detail(s,src):
    if src=='AK':
        t=words(s)
        i=s.index('最优核心出装')
        items=re.findall('alt="([^"]+)"',s[i:i+3000])[:3]
        a=re.findall(r'#\d+ (.{1,30}?) ([\d.]+)% 胜率',t.split('排名 海克斯 胜率')[1].split('下一页')[0])
        win=re.search(r'最优核心出装.{0,45}?胜率 ([\d.]+%)',t)[1]
        return [' → '.join(items)+'  '+win,'   '.join(n+' '+w+'%' for n,w in a[:5])]
    items=read()[5]
    combos=[re.findall(r'item/(\d+)',x) for x in re.findall('<tr.*?</tr>',s) if 'item/' in x]
    core=next(c for c in combos if len(c)==3)
    aug=re.findall('<img alt="([^"]+)"[^>]*aram-augment/',s)
    return [' → '.join(items.get(i,{}).get('name',i) for i in core),'  /  '.join(map(html.unescape,aug[:5]))]

def save(obj,name):
    tmp=DATA/(name+'.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8')
    tmp.replace(DATA/name)
if __name__=='__main__':
    from pathlib import Path
    get=lambda p:Path(p).read_text(encoding='utf8')
    data=parse(get('champions'),get('mayhem'),get('brawl'))
    print(len(data['rows']),data['rows']['157'],[k for k,v in data['rows'].items() if None in v])
    save(data,'sites.json')
    for src,p in [('AK','yasuo'),('OP','build')]:
        info=detail(get(p),src)
        print(info)
        save(info,src+'yasuo16.24.json')
