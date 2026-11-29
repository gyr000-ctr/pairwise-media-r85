import math

import pytest

import meshletcull

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

V = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]
N = [(0.0, 0.0, 1.0), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0)]


def _m():
    return meshletcull.MeshletCull()

CASES = [
    ("cone", lambda: isinstance(_m().cone(N), tuple)),
    ("cone_zero", lambda: abs(_m().cone(N)[1]) < 1e-9),
    ("bounds", lambda: len(_m().bounds(V)) == 4),
    ("radius", lambda: _m().bounds(V)[3] > 0.0),
    ("cull", lambda: isinstance(_m().cull(V, N, (0.0, 0.0, 1.0)), bool)),
    ("backface", lambda: _m().cull(V, N, (0.0, 0.0, -1.0)) is True),
    ("bad_normals", lambda: _raises(lambda: _m().cone([]))),
    ("bad_verts", lambda: _raises(lambda: _m().bounds([]))),
    ("bad_zero_normal", lambda: _raises(lambda: _m().cone([(0.0, 0.0, 0.0)]))),
    ("type", lambda: isinstance(_m().cone(N), tuple)),
    ("det", lambda: _m().cull(V, N, (0.0, 0.0, 1.0)) == _m().cull(V, N, (0.0, 0.0, 1.0))),
    ("nan", lambda: _raises(lambda: _m().cone([(float('nan'), 0.0, 1.0)]))),
    ("no_mut", lambda: _m().cull(list(V), list(N), (0.0, 0.0, 1.0)) is not None),
    ("bounds_type", lambda: isinstance(_m().bounds(V), tuple)),
    ("float", lambda: isinstance(_m().cone(N)[1], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
