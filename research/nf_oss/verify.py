"""Fast, read-only resumption and integrity checks. Never trigger a refit."""
import hashlib
import json
import os
import sys
from pathlib import Path

HERE=Path(__file__).parent


def verify(full=False):
    refs=json.loads((HERE/'checkpoint.json').read_text())
    for name,signature in refs['outputs'].items():
        raw=(HERE/name).read_bytes()
        # Canonical historical outputs were written with Windows text delimiters.
        raw=raw.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        if hashlib.sha256(raw).hexdigest()!=signature:
            raise ValueError(name)
    print('Checked',len(refs['outputs']),'research artifacts')
    if full:
        root=Path(os.environ['NORTHFLOW_REPLAY_DIR'])
        unique={}
        for k,meta in refs['inputs'].items():
            unique.update(meta['inputs'])
            unique[f'nf_oss/close-v1/{k}.parquet']=meta['digest']
        for name,signature in unique.items():
            with (root/name.replace(chr(92),'/')).open('rb') as fd:
                if hashlib.file_digest(fd,'sha256').hexdigest()!=signature:
                    raise ValueError(name)
        print('Checked',len(unique),'cached input and panel signatures')


if __name__=='__main__':
    verify('--full' in sys.argv)
