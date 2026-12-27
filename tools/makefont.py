from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont
import argparse
cli=argparse.ArgumentParser(description='Build a renamed subset of Noto Sans CJK SC Regular')
cli.add_argument('font', type=Path, help='Path to NotoSansCJKsc-Regular.otf')
root = Path(__file__).resolve().parents[1]/'src'
font=TTFont(cli.parse_args().font)
characters=set()
for path in [*root.glob('*.py'),*(root/'data').glob('*.json')]:
    characters.update(path.read_text(encoding='utf-8'))
for code in font.getBestCmap():
    try:
        chr(code).encode('gb2312')
        characters.add(chr(code))
    except UnicodeEncodeError:
        pass
characters.update('✓↗←→↓★▲…')
opts=subset.Options()
opts.name_IDs=['*']
opts.name_languages=['*']
s=subset.Subsetter(options=opts)
s.populate(text=''.join(characters))
s.subset(font)
family='Hex Assistant SC'
psname='HexAssistantSC-Regular'
for item in font['name'].names:
    v={1:family,2:'Regular',3:psname,4:family+' Regular',6:psname,16:family,17:'Regular'}.get(item.nameID)
    if v: item.string=v.encode(item.getEncoding())
cff=font['CFF '].cff
cff.fontNames[0]=psname
cff.topDictIndex[0].FamilyName=family
cff.topDictIndex[0].FullName=family+' Regular'
font.save(root/'assets'/'HexAssistantSC.otf')
print(len(font.getBestCmap()),'font mappings')
