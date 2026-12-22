import json, shutil
from pathlib import Path
src=Path('northflow2/public/data')
out=Path('export')
status=json.loads((src/'status.json').read_text())
assert status['stocks']>=2000 and status['charts']>=status['stocks']*.95
if (out/'status.json').exists():
    old=json.loads((out/'status.json').read_text())
    assert status['day']>=old['day'] and status['stocks']>=old['stocks']*.95
for name in ['archive.json','filter_replay.csv',*(p.name for p in src.glob('*.bin')),'market.json','research.json','status.json','lists.html','market.pdf','mood.json',*[f'matches{n}.json' for n in [1,3,5,10,20]]]:
    shutil.copyfile(src/name,out/name)
for row in json.loads((src/'market.json').read_text())['rows']:
    if row['file']:
        key=row['file'].split('-')[0]
        assert key.isdecimal()
        shutil.copyfile(src/(row['file']+'.json'),out/(key+'.json'))
