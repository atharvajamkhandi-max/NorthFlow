# Reused from NorthFlow 6e510bc, analytics/math_replay.py
import numpy as np


def standardize(train, test):
    med = np.nan_to_num(np.nanmedian(train, axis=0))
    train, test = (np.where(np.isfinite(x), x, med) for x in (train, test))
    low, high = np.percentile(train, [1, 99], axis=0)
    train = train.clip(low, high)
    mu, sd = train.mean(0), train.std(0).clip(min=1e-6)
    return [(x.clip(low, high) - mu) / sd for x in (train, test)]


def fit(x, y, z, logistic=True):
    # Solve penalized normal equations or Newton updates. Never regularize intercept.
    x, z = [np.column_stack([np.ones(len(a)), a]) for a in (x, z)]
    reg = np.eye(x.shape[1]) * len(x) * 0.002
    reg[0, 0] = 0
    if not logistic:
        return (z @ np.linalg.solve(x.T @ x + reg, x.T @ y)).clip(0, 1)
    sigmoid = lambda a: 1 / (1 + np.exp(-a.clip(-30, 30)))
    coef = np.zeros((x.shape[1], y.shape[1]))
    for j, w in enumerate(coef.T):
        for _ in range(9):
            p = sigmoid(x @ w)
            delta = np.linalg.solve(
                (x.T * (p * (1 - p))) @ x + reg, x.T @ (y[:, j] - p) - reg @ w
            )
            w += delta
            if np.max(abs(delta)) < 1e-6:
                break
    return sigmoid(z @ coef)
