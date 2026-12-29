"""Shared at close and during historical replay. No outcome inputs."""

import numpy as np


def features(x):
    a = x[["momentum", "impulse", "pullback", "tight", "volume", "rs"]].to_numpy(float)
    a = np.clip(a / [0.30, 0.40, 0.15, 0.15, 3, 0.15], -1, 1)
    if not np.isfinite(a).all():
        raise ValueError("Missing feature")
    return np.column_stack([a, a[:, 0] * a[:, 4], a[:, 0] * a[:, 3]])


def choose(order, previous, pos, novel=False):
    """Stable fallback after all names absent from the prior horizon."""
    if novel:
        order = sorted(order, key=lambda s: pos - previous.get(s, -1000) <= 20)
    picks = order[:5]
    previous.update(dict.fromkeys(picks, pos))
    return picks
