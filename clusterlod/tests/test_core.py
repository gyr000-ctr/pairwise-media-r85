import math

import pytest

import clusterlod

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _c():
    return clusterlod.ClusterLod(4, 1.0)

CASES = [
    ("error", lambda: _c().error(1.0, 10.0) > 0.0),
    ("falloff", lambda: _c().error(1.0, 100.0) < _c().error(1.0, 10.0)),
    ("select", lambda: isinstance(_c().select(10.0), int)),
    ("clamp", lambda: 0 <= _c().select(10000.0) <= 4),
    ("near_fine", lambda: _c().select(1.0) >= _c().select(100.0)),
    ("bad_levels", lambda: _raises(lambda: clusterlod.ClusterLod(0, 1.0))),
    ("bad_pixel", lambda: _raises(lambda: clusterlod.ClusterLod(4, 0.0))),
    ("bad_dist", lambda: _raises(lambda: _c().error(1.0, 0.0))),
    ("type", lambda: isinstance(_c().error(1.0, 5.0), float)),
    ("det", lambda: _c().select(10.0) == _c().select(10.0)),
    ("nan", lambda: _raises(lambda: _c().error(1.0, float('nan')))),
    ("no_mut", lambda: _c().select(5.0) is not None),
    ("sel_type", lambda: isinstance(_c().select(5.0), int)),
    ("coverage", lambda: isinstance(_c().coverage(10.0), float)),
    ("float", lambda: isinstance(_c().error(2.0, 20.0), float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
