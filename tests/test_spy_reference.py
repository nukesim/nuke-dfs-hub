from io import StringIO
import pandas as pd
import pytest

from nuke_spy_reference import read_reference, blend_reference


def test_alternate_file_blends_ownership_only_and_preserves_zero():
    ref, alternate = read_reference(StringIO("Id,Name,ProjPts,ProjOwn\n1,A,12,30\n2,B,3,0\n3,C,4,2\n"), ["1", "2", "3", "4"])
    p = pd.DataFrame({"ID": ["1", "2", "4"], "Proj": [10., 8., 5.], "Own": [10., 10., 8.], "Ceil": [20., 18., 15.]})
    out, n = blend_reference(p, ref)
    assert alternate and n == 2
    assert list(out.Own) == pytest.approx([24, 3, 8])
    assert list(out.Proj) == list(p.Proj)
    assert list(out.Ceil) == list(p.Ceil)
    assert list(p.Own) == [10., 10., 8.]


def test_canonical_full_override_and_ceiling():
    ref, alternate = read_reference(StringIO("ID,Proj,Own\n1,12,30\n"), ["1"])
    p = pd.DataFrame({"ID": ["1"], "Proj": [10.], "Own": [10.], "Ceil": [20.]})
    out, _ = blend_reference(p, ref, 1, 1)
    assert not alternate
    assert list(out.Proj) == [12.]
    assert list(out.Own) == [30.]
    assert list(out.Ceil) == [22.]


@pytest.mark.parametrize("text", ["Id,ProjOwn\n1,101\n", "Id,ProjOwn\n2,5\n", "Id,ProjOwn\n1,5\n1,5\n", "Id,ProjOwn\n1,NaN\n"])
def test_rejects_invalid_reference(text):
    with pytest.raises(ValueError):
        read_reference(StringIO(text), ["1"])
