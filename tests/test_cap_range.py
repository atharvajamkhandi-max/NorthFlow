import pandas as pd
from dashboard.components.universe_service import CAP_BANDS, cap_mask


def test_cap_range():
    caps = pd.Series([None, 0, 49999, 50000, 100000, 100001])
    assert caps[cap_mask(caps, (50000, 100000))].tolist() == [50000, 100000]
    assert caps[cap_mask(caps, (50000, None))].tolist() == [50000, 100000, 100001]
    assert caps[cap_mask(caps, (0, 49999))].tolist() == [49999]
    band = next(k for k,v in CAP_BANDS.items() if v == (20000, 50000))
    assert caps[cap_mask(caps, band)].tolist() == [49999]
