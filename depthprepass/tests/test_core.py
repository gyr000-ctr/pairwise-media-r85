import math

import pytest

import depthprepass

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _d():
    return depthprepass.DepthPrepass(4, 4, "less")

CASES = [
    ("write", lambda: isinstance(_d().write(0, 0, 0.5), bool)),
    ("depth", lambda: (_d().write(0, 0, 0.5), _d().depth(0, 0))[1] == 0.5),
    ("occlude", lambda: (_d().write(0, 0, 0.5), _d().write(0, 0, 0.9), _d().depth(0, 0))[2] == 0.5),
    ("equal_pass", lambda: (lambda d: (d.write(0, 0, 0.5), d.write(0, 0, 0.5), d.writes())[2] >= 1)(depthprepass.DepthPrepass(4, 4, 'lequal'))),
    ("clear", lambda: (_d().clear(), _d().depth(0, 0))[1] == 1.0),
    ("bad_func", lambda: _raises(lambda: depthprepass.DepthPrepass(4, 4, 'bogus'))),
    ("bad_size", lambda: _raises(lambda: depthprepass.DepthPrepass(0, 4, 'less'))),
    ("bad_pos", lambda: _raises(lambda: _d().write(9, 9, 0.5))),
    ("type", lambda: isinstance(_d().depth(0, 0), float)),
    ("det", lambda: (_d().write(0, 0, 0.5), _d().writes())[1] == (_d().write(0, 0, 0.5), _d().writes())[1]),
    ("nan", lambda: _raises(lambda: _d().write(0, 0, float('nan')))),
    ("no_mut", lambda: _d().write(1, 1, 0.3) is not None),
    ("writes_type", lambda: isinstance(_d().writes(), int)),
    ("bool_type", lambda: isinstance(_d().write(2, 2, 0.4), bool)),
    ("reset", lambda: (_d().write(0, 0, 0.5), _d().clear(), _d().writes())[2] == 0),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
