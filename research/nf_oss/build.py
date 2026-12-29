"""Offline inputs are immutable per run. Never silently reuse a changed cache."""
import os
import json
import time
import hashlib
from pathlib import Path
from .paths import REPORT, OUT, KEY, HERE, FILES, digest, get_panel, SF, ROOT

RUN=OUT/os.getenv('NF_OSS_RUN','close-v1')


def build(pool):
    RUN.mkdir(parents=True,exist_ok=True)
    target=RUN/(pool+'.parquet')
    stamp=target.with_suffix('.json')
    FILES.clear()
    code={name:digest(HERE/name) for name in ('paths.py','audit.py','PROTOCOL.md')}
    if stamp.exists():
        old=json.loads(stamp.read_text())
        assert code==old['code'], 'new method requires new NF_OSS_RUN'
        for name,h in old['inputs'].items():
            assert digest(ROOT/name)==h, name
        assert digest(target)==old['digest']
        return
    assert not target.exists(), 'orphan panel requires review'
    start=time.process_time()
    panel=get_panel(pool)
    assert not panel.duplicated(KEY).any()
    panel.to_parquet(target,index=False)
    meta=dict(pool=pool,code=code,inputs={k:v for k,v in FILES.items() if k not in code},
              rows=len(panel),sha='b7f24b6',digest=digest(target),cpu=time.process_time()-start)
    stamp.write_text(json.dumps(meta,indent=2))
    print(pool,len(panel),meta['cpu'],flush=True)


if __name__=='__main__':
    for pool in ('continuation','sector','shadow'):
        build(pool)
