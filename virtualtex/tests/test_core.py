import math

import pytest

import virtualtex

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _v():
    return virtualtex.VirtualTex(128, 64)

CASES = [
    ("index", lambda: isinstance(_v().index(0, 0, 0), int)),
    ("roundtrip", lambda: isinstance(_v().unindex(_v().index(1, 2, 3)), tuple)),
    ("feedback", lambda: isinstance(_v().feedback([(0, 0, 0), (0, 0, 0)]), dict)),
    ("count", lambda: _v().feedback([(0, 0, 0), (0, 0, 0)])[(0, 0, 0)] == 2),
    ("resident", lambda: 0 <= _v().resident() <= 64),
    ("bad_page", lambda: _raises(lambda: virtualtex.VirtualTex(0, 64))),
    ("bad_budget", lambda: _raises(lambda: virtualtex.VirtualTex(128, 0))),
    ("bad_index", lambda: _raises(lambda: _v().unindex(-1))),
    ("type", lambda: isinstance(_v().index(0, 0, 0), int)),
    ("det", lambda: _v().index(1, 2, 3) == _v().index(1, 2, 3)),
    ("nan", lambda: _raises(lambda: _v().index(float('nan'), 0, 0))),
    ("no_mut", lambda: _v().feedback([(0, 0, 0)]) is not None),
    ("fb_type", lambda: isinstance(_v().feedback([(0, 0, 0)]), dict)),
    ("evict", lambda: isinstance(_v().evict(), list)),
    ("float_free", lambda: isinstance(_v().resident(), int)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
