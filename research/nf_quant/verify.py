"""Verify aggregate results without rebuilding predictions."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import os

HERE=Path(__file__).parent
def main():
    ref=json.loads((HERE/'checkpoint.json').read_text())
    for name,h in ref['published'].items():
        if sha256((HERE/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()!=h:
            raise ValueError(name)
    print('Verified',len(ref['published']),'tracked files')
    if '--full' in sys.argv:
        for name,h in ref['local'].items():
            p=Path(os.environ['NORTHFLOW_REPLAY_DIR'])/name
            d=sha256()
            with p.open('rb') as f:
                for block in iter(lambda:f.read(1024*1024),b''):
                    d.update(block)
            if d.hexdigest()!=h:
                raise ValueError(name)
        print('Verified',len(ref['local']),'local input and result files')
if __name__=='__main__':
    main()
