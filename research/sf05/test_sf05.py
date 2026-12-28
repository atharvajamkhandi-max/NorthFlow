import numpy as np
import pandas as pd
from . import walk as w
from .panel import paths


def test_asof(tmp_path):
    c = pd.bdate_range("2017-01-02", periods=520)
    a = np.arange(len(c))
    x = pd.DataFrame(dict(date=c, symbol="X", sector="A", pos=a, u=np.sin(a)))
    y = pd.DataFrame(dict(net5=np.cos(a) * 0.1, hit5=1, fail5=0))
    p = tmp_path / "p"
    p.mkdir()
    r = w.simulate(x, ["u"], y, "sector", 5, c, p)
    assert (r.maturedThrough < r.testStart).all()
    assert r[r.model == "roll126"].trainDates.max() == 126
    assert r[r.model == "frozen"].trainingEnd.nunique() == 1
    assert (
        r[r.model == "quarter"].updated.nunique()
        < r[r.model == "expanding"].updated.nunique()
    )
    key = r.fold.unique()[4]
    j = c.get_loc(r[r.fold == key].testStart.iloc[0])
    y.loc[j - 7 :, "net5"] = 0.28
    z = tmp_path / "z"
    z.mkdir()
    w.simulate(x, ["u"], y, "sector", 5, c, z)
    pd.testing.assert_frame_equal(
        pd.read_parquet(p / (key + ".parquet")), pd.read_parquet(z / (key + ".parquet"))
    )


def test_moments():
    a = np.array([[1.0, np.nan], [2, 2], [5, 4], [8, 6]])
    y = np.arange(20).reshape(4, 5)
    mu, sd, prior, beta = w.fit(w.moments(a, y), 2)
    z = np.nan_to_num(a - np.nanmean(a, axis=0))
    z = z / z.std(axis=0)
    assert np.allclose(
        beta, np.linalg.solve(z.T @ z + 0.4 * np.eye(2), z.T @ (y - y.mean(0)))
    )


def test_entry_and_breaks():
    dates = pd.bdate_range("2020-01-01", periods=23)
    p = pd.DataFrame(
        dict(
            symbol="X",
            date=dates,
            open=100.0,
            close=100.0,
            high=102.0,
            low=99.0,
            breaks=False,
            cash=0.0,
            factor=1.0,
        )
    )
    p.loc[1, "cash"] = 10
    p.loc[2, "cash"] = 2
    p.loc[5:, "close"] = 50
    p.loc[5, "factor"] = 2
    p.loc[6, "breaks"] = True
    row = paths(pd.DataFrame(dict(date=[dates[0]], symbol="X", pos=0)), p, dates).iloc[
        0
    ]
    assert np.isclose(row.net5, 0.014) and np.isnan(row.net10)


def test_unsorted_inputs():
    from .prepare import features, KEY

    dates = pd.bdate_range("2020-01-01", periods=64)
    p = pd.DataFrame(
        dict(
            date=dates,
            symbol="X",
            open=20.0,
            close=np.arange(64) + 20.0,
            low=19.0,
            high=90.0,
            factor=1.0,
            turnover=1.1e7,
            r=0.01,
            volume=2,
            eq=True,
            sector="A",
            delivery=40.0,
            breaks=False,
        )
    )
    p = pd.concat([p, p.assign(symbol="Y", turnover=0.0)], ignore_index=True)
    ordered = features(p.sort_values(KEY), 2020)
    mixed = features(p.sample(frac=1, random_state=1), 2020)
    assert len(mixed) == 5 and set(mixed.symbol) == {"X"}
    pd.testing.assert_frame_equal(ordered, mixed.sort_values(KEY))
    assert np.isclose(ordered.iloc[-1].mom, 83 / 63 - 1)


def test_budget_and_duplicates():
    from .economics import book

    p = pd.DataFrame(
        dict(
            pos=[0, 0, 1, 2],
            symbol=["A", "B", "A", "A"],
            sector=["E", "E", "E", "E"],
            m1=0.04,
            m2=0.1,
        )
    )
    path, m, j = book(p, 2, 2, pd.bdate_range("2020-01-01", periods=5), 4, False)
    assert j.tolist() == [0, 3]
    assert m["maxPositions"] == 1 and np.isclose(
        m["portfolio"], 0.5 * ((1 + 0.094 / 2) ** 2 - 1)
    )
    assert m["cost100"] < m["portfolio"] < m["cost30"]
    assert np.isclose(path.equity.iloc[0], 1)


def test_archive_contract():
    import json

    web = w.ROOT / "web"
    summary = json.loads((web / "summary.json").read_text())
    for k, days in summary["days"].items():
        assert days == sorted(set(days))
        for year in set(d[:4] for d in days):
            items = json.loads((web / (k + year + ".json")).read_text())
            assert set(items) == {d for d in days if d.startswith(year)}
            for day, entry in items.items():
                assert all(c[1] <= entry["cut"] < day for c in entry["examples"])
                assert all(len(v) == 9 for v in entry["items"])
    c = pd.read_csv(w.ROOT / "contrasts.csv").dropna(subset=["holm"])
    assert len(c) == 3 and (c.holm >= c.p).all()
    fits = pd.read_csv(w.ROOT / "folds.csv").query('model!="baseline"')
    assert (fits.maturedThrough < fits.updated).all() and (
        fits.updated <= fits.testStart
    ).all()
    cal = w.dates()
    assert (
        cal.get_indexer(pd.to_datetime(fits.maturedThrough)) + 3
        <= cal.get_indexer(pd.to_datetime(fits.updated))
    ).all()
    assert not fits.duplicated(["model", "pool", "fold"]).any()
