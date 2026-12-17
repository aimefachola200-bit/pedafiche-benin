import conftest  # noqa: F401
import pytest

from pedafiche import secondaire_banque as SB
from test_web import APP, _amorcer, _connexion

pytestmark = pytest.mark.skipif(not SB.disponible(), reason="banque du secondaire absente")


def test_banque_par_classe():
    total = 0
    for code, _, nb in SB.CLASSES:
        base = SB.liste(code)
        assert len(base) == nb, code
        total += len(base)
    assert total == 4343
    base = SB.liste("3e")
    assert SB.matieres(base)
    assert len(SB.filtrer(base, "", "")) == len(base)
    assert 0 < len(SB.filtrer(base, "", "pollution")) < len(base)


def test_pages_et_acces():
    _amorcer()
    assert APP.test_client().get("/secondaire").status_code == 302
    c = _connexion("koffi", "Secret2026")
    assert c.get("/secondaire").status_code == 200
    r = c.get("/secondaire/3e")
    assert r.status_code == 200 and "Page 1 sur" in r.get_data(as_text=True)
    assert c.get("/secondaire/3e?p=2").status_code == 200
    assert c.get("/secondaire/3e/0").status_code == 200
    assert c.get("/secondaire/3e/99999").status_code == 404
    assert c.get("/secondaire/zz").status_code == 404
