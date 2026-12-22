import io

import pytest

from motas_app.services.konum import KonumHatasi, KoordinatHatasi, konum_tablosu_oku, koordinat_dogrula


@pytest.mark.parametrize("enlem, boylam", [
    ("38.3554", "38.3095"), ("38,3554", "38,3095"), (" 38.3554 ", "38.3095"), (38.3554, 38.3095)])
def test_gecerli_koordinat(enlem, boylam):
    assert koordinat_dogrula(enlem, boylam) == (38.3554, 38.3095)


@pytest.mark.parametrize("enlem, boylam", [
    ("", "38.3"), (None, "38.3"), ("abc", "38.3"), ("nan", "38.3"), ("inf", "38.3"), ("41.0082", "28.9784"),
    ("0", "0"), ("38.3.5", "38.3"), ("1e1", "38.3"), ("38.35; DROP", "38.3")])
def test_gecersiz_koordinat(enlem, boylam):
    with pytest.raises(KoordinatHatasi):
        koordinat_dogrula(enlem, boylam)


def test_eksik_sutun_ve_yanlis_uzanti():
    for icerik, ad in ((b"kod,enlem\n1,38\n", "d.csv"), (b"", "d.exe")):
        with pytest.raises(KonumHatasi):
            konum_tablosu_oku(io.BytesIO(icerik), ad)
