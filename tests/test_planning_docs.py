import io
import json
import conftest  # noqa: F401
from pedafiche import db
from test_web import APP, _connexion, _jeton, _amorcer


def _cid(nom):
    return db.q("SELECT id FROM classes WHERE nom=?", (nom,), un=True)["id"]


def test_planning_mensuel_calendrier_et_edition():
    _amorcer()
    cm2 = _cid("CM2 A")
    k = _connexion("koffi", "Secret2026")
    t = k.get(f"/classe/{cm2}/planning-mensuel?mois=2026-12").get_data(as_text=True)
    assert "Décembre 2026" in t and "Congés de fin du premier trimestre" in t and "jour(s) de classe" in t
    sep = k.get(f"/classe/{cm2}/planning-mensuel?mois=2026-09").get_data(as_text=True)
    assert "13 jour(s) de classe" in sep                       # rentrée le 14 septembre
    j = _jeton(k, f"/classe/{cm2}/planning-mensuel")
    r = k.post(f"/classe/{cm2}/planning-mensuel?mois=2026-10", data={"_csrf": j, "action": "enregistrer", "t_francais": "Mon contenu perso"})
    assert r.status_code == 302
    assert "Mon contenu perso" in k.get(f"/classe/{cm2}/planning-mensuel?mois=2026-10").get_data(as_text=True)
    k.post(f"/classe/{cm2}/planning-mensuel?mois=2026-10", data={"_csrf": j, "action": "retablir"})
    assert "Mon contenu perso" not in k.get(f"/classe/{cm2}/planning-mensuel?mois=2026-10").get_data(as_text=True)
    assert k.get(f"/classe/{cm2}/planning-mensuel.pdf?mois=2026-11").data[:4] == b"%PDF"
    assert k.get(f"/classe/{cm2}/planning-mensuel.docx?mois=2026-11").data[:2] == b"PK"
    assert k.get(f"/classe/{_cid('CE1 A')}/planning-mensuel").status_code == 403        # pas sa classe


def test_mes_documents_export_import():
    _amorcer()
    cm2 = _cid("CM2 A")
    k = _connexion("koffi", "Secret2026")
    j = _jeton(k, "/mes-documents")
    db.ex("INSERT INTO journal(classe_id, jour, creneau, matiere, titre, realise) VALUES (?,?,?,?,?,?)", (cm2, "2026-10-05", "8h", "francais", "Lecture test", "oui"))
    db.ex("INSERT OR REPLACE INTO planning_mois(classe_id, mois, matiere, texte) VALUES (?,?,?,?)", (cm2, "2026-11", "maths", "Plan maths perso"))
    r = k.get("/mes-documents/export")
    o = json.loads(r.data)
    assert o["format"] == "pedafiche-documents-1" and len(o["classes"]) == 1 and o["classes"][0]["journal"][0]["titre"] == "Lecture test"
    db.ex("DELETE FROM journal WHERE classe_id=? AND titre='Lecture test'", (cm2,))
    db.ex("DELETE FROM planning_mois WHERE classe_id=?", (cm2,))
    # une classe etrangere dans le fichier est ignoree
    o["classes"].append({"nom": "CE1 A", "cours": "CE1", "annee": "2026-2027", "journal": [{"jour": "2026-10-06", "titre": "Intrus", "realise": "oui"}]})
    r = k.post("/mes-documents/import", data={"_csrf": j, "fichier": (io.BytesIO(json.dumps(o).encode()), "x.pedafiche")}, content_type="multipart/form-data")
    assert r.status_code == 302
    assert db.q("SELECT COUNT(*) n FROM journal WHERE classe_id=? AND titre='Lecture test'", (cm2,), un=True)["n"] == 1
    assert db.q("SELECT 1 FROM journal WHERE titre='Intrus'", un=True) is None
    assert db.q("SELECT texte FROM planning_mois WHERE classe_id=?", (cm2,), un=True)["texte"] == "Plan maths perso"
    k.post("/mes-documents/import", data={"_csrf": j, "fichier": (io.BytesIO(json.dumps(o).encode()), "x.pedafiche")}, content_type="multipart/form-data")
    assert db.q("SELECT COUNT(*) n FROM journal WHERE classe_id=? AND titre='Lecture test'", (cm2,), un=True)["n"] == 1      # pas de doublon
    r = k.post("/mes-documents/import", data={"_csrf": j, "fichier": (io.BytesIO(b"pas du json"), "x.pedafiche")}, content_type="multipart/form-data")
    assert r.status_code == 302
    assert "Mes documents" in k.get("/mes-documents").get_data(as_text=True)
