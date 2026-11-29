import math

import pytest

import materialid

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

BUF = [[1, 2], [2, 3]]


def _m():
    return materialid.MaterialId()

CASES = [
    ("pack", lambda: isinstance(_m().pack(3, 1), int)),
    ("roundtrip", lambda: _m().unpack(_m().pack(7, 2)) == (7, 2)),
    ("buckets", lambda: isinstance(_m().buckets(BUF), dict)),
    ("sum", lambda: sum(_m().buckets(BUF).values()) == 4),
    ("order", lambda: list(_m().buckets(BUF).keys()) == sorted(_m().buckets(BUF).keys())),
    ("bad_mid", lambda: _raises(lambda: _m().pack(-1, 0))),
    ("bad_flags", lambda: _raises(lambda: _m().pack(1, 99))),
    ("bad_buf", lambda: _raises(lambda: _m().buckets([]))),
    ("type", lambda: isinstance(_m().pack(1, 0), int)),
    ("det", lambda: _m().pack(1, 0) == _m().pack(1, 0)),
    ("nan", lambda: _raises(lambda: _m().pack(1.5, 0))),
    ("no_mut", lambda: _m().buckets([r[:] for r in BUF]) is not None),
    ("bucket_type", lambda: isinstance(_m().buckets(BUF), dict)),
    ("transparent", lambda: isinstance(_m().transparent(1), bool)),
    ("unpack_type", lambda: isinstance(_m().unpack(5), tuple)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
