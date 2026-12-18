import conftest  # noqa: F401
import pytest

from pedafiche import secondaire_banque as SB
from test_web import APP, _amorcer, _connexion

pytestmark = pytest.mark.skipif(not (SB._dossier() / "figures.json").exists(), reason="figures absentes")


def test_figures_associees():
    trouve = 0
    for code, _, _ in SB.CLASSES:
        for e in SB.liste(code):
            fg = SB.figures_de(e)
            trouve += bool(fg)
            for f, _l in fg:
                assert (SB._dossier() / "figures" / f).exists()
    assert trouve >= 18


def test_route_figure():
    _amorcer()
    c = _connexion("koffi", "Secret2026")
    nom = SB.figures_de(next(e for e in SB.liste("6e") if "losange ABDC" in e.get("texte", "")))[0][0]
    r = c.get("/secondaire/figure/" + nom)
    assert r.status_code == 200 and r.data[:4] == b"\x89PNG"
    assert c.get("/secondaire/figure/..%2Fconfig.py").status_code == 404
    assert c.get("/secondaire/figure/inconnu.png").status_code == 404
    assert APP.test_client().get("/secondaire/figure/" + nom).status_code == 302
