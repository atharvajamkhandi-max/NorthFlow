from pathlib import Path
import os
os.environ.setdefault("NORTHFLOW_REPLAY_DIR",str(Path.cwd()))
import numpy as np
import pandas as pd
from .paths import measure
from .evaluate import disjoint, measure_discovery, rankers, MODELS


def test_split_next_bar_and_cutoff():
    close=np.array([[100,51,54],[100,51,54]],float)
    high=np.array([[200,52.5,55]]*2,float)
    low=np.array([[25,47.5,51]]*2,float)
    factor=np.array([[3,2,1]]*2,float)
    good=np.array([[1,1,1],[1,0,1]],bool)
    a=measure(close,high,low,factor,good)
    assert np.isclose(a['mfe'][0],10) and np.isclose(a['mae'][0],-5)
    assert a['t5'][0]==a['down'][0]==1 and a['t7'][0]==a['t10'][0]==2
    assert np.isnan(a['t15'][0]) and np.isclose(a['end'][0],8)
    assert all(np.isnan(v[1]) for v in a.values())


def test_episodes_and_lead():
    z=pd.DataFrame(dict(pos=[1,3,20,21,22,1],symbol=list('AAAAAB'),date=pd.Timestamp('2020-01-01')))
    assert set(disjoint(z,20))=={0,3,5}
    a=z.iloc[[0,5]].assign(touch=[3,2])
    q=measure_discovery(a,z.iloc[[1,5]])
    assert q['discovered']==1 and q['onAnchor']==1 and q['meanLead']==1


def test_ranking_independent_of_outcome():
    v=pd.DataFrame({k:[.1,.4] for k in MODELS+['leadership','emerging','broadening']})
    v=v.assign(pos=4,gapUp=False)
    pd.testing.assert_frame_equal(rankers(v),rankers(v.assign(mfe=[1000,-50],t7=1)))
