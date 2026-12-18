import conftest  # noqa: F401
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import pytest

from pedafiche import maj_donnees as MD

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def test_versions():
    assert MD.plus_recente("2.5.9", "2.5.8") and not MD.plus_recente("2.5.8", "2.5.8") and MD.plus_recente("v2.10.0", "2.9.9")


def test_manifeste_et_cheminsur():
    import fabriquer_maj_donnees as FM
    m = FM.manifeste()
    assert m["fichiers"] and all(len(v[0]) == 64 for v in m["fichiers"].values())
    assert MD._chemin_sur("secondaire/banque-3e.json") and not MD._chemin_sur("../x") and not MD._chemin_sur("C:/x")


def test_mise_a_jour_simulee(tmp_path, monkeypatch):
    monkeypatch.setenv("PEDAFICHE_DB", str(tmp_path / "inst" / "pedafiche.db"))
    inst = tmp_path / "inst_data"
    (inst / "secondaire").mkdir(parents=True)
    (inst / "a.json").write_text('{"a":1}', encoding="utf-8")
    (inst / "secondaire" / "banque-3e.json").write_text("[1]", encoding="utf-8")
    nouveau = b'[1,2,3]'
    sha = hashlib.sha256(nouveau).hexdigest()
    sha_a = hashlib.sha256(b'{"a":1}').hexdigest()
    info = {"version": "99.0.0", "fichiers": {"a.json": [sha_a, 7], "secondaire/banque-3e.json": [sha, len(nouveau)], "secondaire/banque-6e.json": [sha, len(nouveau)]}}
    vus = []

    def faux(url, tmax=25):
        vus.append(url)
        return io.BytesIO(json.dumps(info).encode() if url.endswith("MAJ-DONNEES.json") else nouveau)
    monkeypatch.setattr(MD, "_http", faux)
    res = MD.verifier(inst)
    assert res.startswith("prete") and "2 fichier" in res
    assert sum(1 for u in vus if "raw.githubusercontent.com" in u and "v99.0.0" in u) == 2        # a.json inchange : pas retelecharge
    d = MD.dossier_actif()
    assert d and (d / "secondaire" / "banque-3e.json").read_bytes() == nouveau and (d / "a.json").exists()
    assert (inst / "secondaire" / "banque-3e.json").read_text(encoding="utf-8") == "[1]"     # donnees d'origine intactes
    assert MD.verifier(inst).startswith("prete")                                              # deja prete : rien de plus


def test_fichier_corrompu_refuse(tmp_path, monkeypatch):
    monkeypatch.setenv("PEDAFICHE_DB", str(tmp_path / "inst" / "pedafiche.db"))
    inst = tmp_path / "d"
    inst.mkdir()
    info = {"version": "99.0.1", "fichiers": {"x.json": ["0" * 64, 3]}}
    monkeypatch.setattr(MD, "_http", lambda url, tmax=25: io.BytesIO(json.dumps(info).encode() if url.endswith("MAJ-DONNEES.json") else b"abc"))
    with pytest.raises(ValueError):
        MD.verifier(inst)
    assert MD.dossier_actif() is None


def test_adresse_refusee():
    with pytest.raises(ValueError):
        MD._http("http://exemple.fr/x")
