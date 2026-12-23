"""Planning mensuel d'une classe et « Mes documents » (export / import) -- PedaFiche 2.5.10.

Planning mensuel : jours de classe du mois d'apres le calendrier scolaire officiel (conges, vacances et feries exclus), contenu du mois
de la planification annuelle officielle (modifiable par l'enseignant, retablissement possible), semaines du mois avec les fiches
proposees. PDF et Word. Presentation : comme GESCOL / SCOLARIS (matiere, contenu du mois, puis semaine par semaine).
Mes documents : export d'un fichier .pedafiche (JSON) des documents de l'enseignant (suivi des fiches, cahier journal, emploi du temps,
plannings mensuels, mes fiches) pour ses classes ; import (fusion) dans le meme compte ou un autre appareil.
"""
from __future__ import annotations

import io
import json
import re
from datetime import date, datetime, timedelta

from flask import abort, flash, g, redirect, render_template, request, url_for
from docx import Document
from docx.shared import Pt

from .. import calendrier, config, corpus, db, pdf, progression

FORMAT = "pedafiche-documents-1"
RE_MOIS = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
MAX_IMPORT = 4_000_000
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
SCHEMA = """CREATE TABLE IF NOT EXISTS planning_mois (
  classe_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE, mois TEXT NOT NULL, matiere TEXT NOT NULL, texte TEXT NOT NULL,
  PRIMARY KEY (classe_id, mois, matiere));"""


def mois_scolaires(annee: str = config.ANNEE) -> list[tuple[int, int]]:
    a1, a2 = (int(x) for x in annee.split("-"))
    return [(a1 if m >= 9 else a2, m) for m in progression.MOIS_ORDRE]


def semaines_du_mois(an: int, mois: int, annee: str = config.ANNEE) -> list[date]:
    """Lundis des semaines de classe qui comptent au moins un jour de classe dans le mois."""
    jc = [d for d in calendrier.jours_de_classe(annee) if d.year == an and d.month == mois]
    return sorted({d - timedelta(days=d.weekday()) for d in jc})


def hors_classe(an: int, mois: int, annee: str = config.ANNEE) -> list[str]:
    out = []
    d = date(an, mois, 1)
    while d.month == mois:
        if d.weekday() < 5 and d not in calendrier.jours_de_classe(annee):
            ev = [e["libelle"] for e in calendrier.evenements_du_jour(d, annee)]
            if ev:
                out.append(f"{calendrier.JOURS[d.weekday()][:3]}. {d.strftime('%d/%m')} : {ev[0]}")
        d += timedelta(days=1)
    return out


def donnees_mois(c, an: int, mois: int) -> dict:
    cle = f"{an}-{mois:02d}"
    ligne = next((p for p in progression.progression_annuelle(c["cours"]) if p["mois"] == progression.MOIS_NOMS[mois]), None)
    perso = {r["matiere"]: r["texte"] for r in db.q("SELECT matiere, texte FROM planning_mois WHERE classe_id=? AND mois=?", (c["id"], cle))}
    mats = []
    for m in progression.PLAN_COLS:
        off = ligne["matieres"][m]["texte"] if ligne else ""
        mats.append({"cle": m, "lib": corpus.LIB_MAT[m], "officiel": off, "texte": perso.get(m, off), "modifie": m in perso,
                     "nb_fiches": len(ligne["matieres"][m]["fiches"]) if ligne else 0})
    jc = [d for d in calendrier.jours_de_classe(config.ANNEE) if d.year == an and d.month == mois]
    sem = []
    for lundi in semaines_du_mois(an, mois):
        jours = [d for d in jc if lundi <= d < lundi + timedelta(days=7)]
        fs = progression.fiches_de_la_semaine(c["cours"], lundi, config.ANNEE) if ligne else {}
        sem.append({"lundi": lundi, "nb": len(jours), "fiches": {corpus.LIB_MAT[m]: l for m, l in fs.items() if l}})
    return {"cle": cle, "nom": progression.MOIS_NOMS[mois], "an": an, "nb_jours": len(jc), "mats": mats, "semaines": sem,
            "hors": hors_classe(an, mois), "officiel": ligne is not None}


def mois_demande():
    v = request.values.get("mois", "")
    ms = mois_scolaires()
    if RE_MOIS.match(v) and (int(v[:4]), int(v[5:])) in ms:
        return int(v[:4]), int(v[5:])
    j = date.today()
    return (j.year, j.month) if (j.year, j.month) in ms else ms[0]


def docx_planning(c, d, titulaire: str) -> bytes:
    doc = Document()
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(10)
    doc.add_heading(f"Planning mensuel - {c['nom']} - {d['nom']} {d['an']}", 1)
    doc.add_paragraph(f"{titulaire} - {c['ecole']} - {c['circonscription']} - année scolaire {config.ANNEE}")
    doc.add_paragraph(f"{d['nb_jours']} jour(s) de classe d'après le calendrier scolaire."
                      + (" Hors classe : " + " ; ".join(d["hors"]) + "." if d["hors"] else ""))
    t = doc.add_table(rows=1, cols=2)
    t.style = "Table Grid"
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Matière (planification annuelle)", "Contenu du mois"
    for m in d["mats"]:
        if m["texte"]:
            r = t.add_row().cells
            r[0].text, r[1].text = m["lib"], m["texte"]
    for s in d["semaines"]:
        doc.add_heading(f"Semaine du {s['lundi'].strftime('%d/%m/%Y')} - {s['nb']} jour(s) de classe", 3)
        for lib, fs in s["fiches"].items():
            doc.add_paragraph(f"{lib} : " + " ; ".join(f["titre"] for f in fs[:6]), style="List Bullet")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def register(app, H):
    classe_ou_403, connecte = H.classe_ou_403, H.connecte
    db.ex(SCHEMA)

    @app.route("/classe/<int:cid>/planning-mensuel", methods=["GET", "POST"])
    @connecte
    def planning_mensuel(cid):
        c = classe_ou_403(cid)
        an, mois = mois_demande()
        cle = f"{an}-{mois:02d}"
        if request.method == "POST":
            if request.form.get("action") == "retablir":
                db.ex("DELETE FROM planning_mois WHERE classe_id=? AND mois=?", (cid, cle))
                flash("Planification officielle rétablie pour ce mois.", "ok")
            else:
                d0 = donnees_mois(c, an, mois)
                for m in d0["mats"]:
                    t = (request.form.get("t_" + m["cle"]) or "").strip()[:3000]
                    if t and t != m["officiel"].strip():
                        db.ex("INSERT OR REPLACE INTO planning_mois(classe_id, mois, matiere, texte) VALUES (?,?,?,?)", (cid, cle, m["cle"], t))
                    else:
                        db.ex("DELETE FROM planning_mois WHERE classe_id=? AND mois=? AND matiere=?", (cid, cle, m["cle"]))
                flash("Planning du mois enregistré.", "ok")
            return redirect(url_for("planning_mensuel", cid=cid, mois=cle))
        ms = mois_scolaires()
        return render_template("planning_mensuel.html", c=c, d=donnees_mois(c, an, mois), cle=cle,
                               mois_liste=[(f"{a}-{m:02d}", f"{progression.MOIS_NOMS[m]} {a}") for a, m in ms])

    @app.route("/classe/<int:cid>/planning-mensuel.pdf")
    @connecte
    def planning_mensuel_pdf(cid):
        c = classe_ou_403(cid)
        an, mois = mois_demande()
        d = donnees_mois(c, an, mois)
        lignes = [[m["lib"], m["texte"]] for m in d["mats"] if m["texte"]]
        lignes += [[f"Semaine du {s['lundi'].strftime('%d/%m')} ({s['nb']} j)",
                    "\n".join(f"{lib} : " + " ; ".join(f["titre"] for f in fs[:6]) for lib, fs in s["fiches"].items()) or "Pas de nouvelle fiche prévue"]
                   for s in d["semaines"]]
        sous = f"{c['ecole']} · {c['nom']} · {d['nb_jours']} jour(s) de classe" + (" · Hors classe : " + " ; ".join(d["hors"]) if d["hors"] else "")
        return H.reponse_pdf(pdf.tableau_pdf(f"PLANNING MENSUEL — {d['nom'].upper()} {an}", sous, ["Matière / semaine", "Contenu"],
                                             lignes or [["", "Aucune donnée"]], [1.6, 6], H.ctx_pdf(c), 8.5),
                             f"planning_{c['cours']}_{d['cle']}.pdf")

    @app.route("/classe/<int:cid>/planning-mensuel.docx")
    @connecte
    def planning_mensuel_docx(cid):
        c = classe_ou_403(cid)
        an, mois = mois_demande()
        d = donnees_mois(c, an, mois)
        r = app.response_class(docx_planning(c, d, f"{g.user['prenom']} {g.user['nom']}".strip()), mimetype=DOCX)
        r.headers["Content-Disposition"] = f'attachment; filename="planning_{c["cours"]}_{d["cle"]}.docx"'
        return r

    # ------------------------------------------------------------------ mes documents
    def mes_classes():
        return [dict(r) for r in db.q("SELECT c.* FROM classes c JOIN affectations a ON a.classe_id=c.id WHERE a.user_id=? ORDER BY c.cours, c.nom", (g.user["id"],))]

    def compter(cs):
        ids = [c["id"] for c in cs] or [0]
        ph = ",".join("?" * len(ids))
        n = lambda sql, p=ids: db.q(sql, p, un=True)["n"]  # noqa: E731
        return {"classes": len(cs), "suivi": n(f"SELECT COUNT(*) n FROM suivi WHERE classe_id IN ({ph}) AND date_realisee IS NOT NULL"),
                "journal": n(f"SELECT COUNT(*) n FROM journal WHERE classe_id IN ({ph})"),
                "plannings": n(f"SELECT COUNT(DISTINCT classe_id||mois) n FROM planning_mois WHERE classe_id IN ({ph})"),
                "fiches": n("SELECT COUNT(*) n FROM mes_fiches WHERE user_id=?", (g.user["id"],))}

    @app.route("/mes-documents")
    @connecte
    def mes_documents():
        return render_template("mes_documents.html", cs=mes_classes(), nb=compter(mes_classes()))

    @app.route("/mes-documents/export")
    @connecte
    def mes_documents_export():
        out = {"format": FORMAT, "annee": config.ANNEE, "cree": datetime.now().strftime("%Y-%m-%d %H:%M"), "classes": []}
        for c in mes_classes():
            i = c["id"]
            out["classes"].append({
                "nom": c["nom"], "cours": c["cours"], "annee": c["annee"],
                "suivi": [dict(r) for r in db.q("SELECT fiche_id, date_realisee, observation FROM suivi WHERE classe_id=?", (i,))],
                "journal": [dict(r) for r in db.q("SELECT jour, creneau, matiere, titre, fiche_id, realise, observation FROM journal WHERE classe_id=?", (i,))],
                "edt": (db.q("SELECT contenu FROM edt_classe WHERE classe_id=?", (i,), un=True) or {"contenu": None})["contenu"],
                "planning": [dict(r) for r in db.q("SELECT mois, matiere, texte FROM planning_mois WHERE classe_id=?", (i,))]})
        out["mes_fiches"] = [dict(r) for r in db.q("SELECT cours, base_id, titre, matiere, contenu FROM mes_fiches WHERE user_id=?", (g.user["id"],))]
        H.audit("export_documents", f"{len(out['classes'])} classe(s)")
        r = app.response_class(json.dumps(out, ensure_ascii=False), mimetype="application/json")
        r.headers["Content-Disposition"] = f'attachment; filename="pedafiche-documents-{date.today().isoformat()}.pedafiche"'
        return r

    def texte(v, n):
        return str(v if v is not None else "")[:n]

    @app.route("/mes-documents/import", methods=["POST"])
    @connecte
    def mes_documents_import():
        f = request.files.get("fichier")
        if not f or not f.filename:
            flash("Choisissez un fichier .pedafiche.", "erreur")
            return redirect(url_for("mes_documents"))
        brut = f.read(MAX_IMPORT + 1)
        try:
            if len(brut) > MAX_IMPORT:
                raise ValueError
            o = json.loads(brut.decode("utf-8"))
            if o.get("format") != FORMAT or not isinstance(o.get("classes"), list):
                raise ValueError
        except (ValueError, UnicodeDecodeError, AttributeError):
            flash("Ce fichier n'est pas un fichier de documents PédaFiche valide.", "erreur")
            return redirect(url_for("mes_documents"))
        mes = {(c["nom"], c["cours"], c["annee"]): c["id"] for c in mes_classes()}
        n = {"suivi": 0, "journal": 0, "planning": 0, "fiches": 0}
        ignorees = 0
        for c in o["classes"]:
            if not isinstance(c, dict):
                continue
            cid = mes.get((c.get("nom"), c.get("cours"), c.get("annee")))
            if not cid:
                ignorees += 1                       # classe qui n'est pas la sienne : jamais importee
                continue
            for s in c.get("suivi") or []:
                if isinstance(s, dict) and s.get("fiche_id") and s.get("date_realisee"):
                    db.ex("INSERT OR REPLACE INTO suivi(classe_id, fiche_id, date_realisee, observation) VALUES (?,?,?,?)",
                          (cid, texte(s["fiche_id"], 80), texte(s["date_realisee"], 10), texte(s.get("observation"), 500)))
                    n["suivi"] += 1
            for j in c.get("journal") or []:
                if isinstance(j, dict) and j.get("titre") and re.match(r"^\d{4}-\d{2}-\d{2}$", str(j.get("jour", ""))):
                    if not db.q("SELECT 1 FROM journal WHERE classe_id=? AND jour=? AND creneau=? AND titre=?", (cid, j["jour"], texte(j.get("creneau"), 30), texte(j["titre"], 200)), un=True):
                        db.ex("INSERT INTO journal(classe_id, jour, creneau, matiere, titre, fiche_id, realise, observation) VALUES (?,?,?,?,?,?,?,?)",
                              (cid, j["jour"], texte(j.get("creneau"), 30), texte(j.get("matiere"), 20), texte(j["titre"], 200), texte(j.get("fiche_id"), 80),
                               j.get("realise") if j.get("realise") in ("oui", "partiel", "non") else "oui", texte(j.get("observation"), 500)))
                        n["journal"] += 1
            for p in c.get("planning") or []:
                if isinstance(p, dict) and RE_MOIS.match(str(p.get("mois", ""))) and p.get("matiere") in progression.PLAN_COLS and p.get("texte"):
                    db.ex("INSERT OR REPLACE INTO planning_mois(classe_id, mois, matiere, texte) VALUES (?,?,?,?)", (cid, p["mois"], p["matiere"], texte(p["texte"], 3000)))
                    n["planning"] += 1
            if c.get("edt") and not db.q("SELECT 1 FROM edt_classe WHERE classe_id=?", (cid,), un=True):
                try:
                    json.loads(c["edt"])
                    db.ex("INSERT INTO edt_classe(classe_id, contenu) VALUES (?,?)", (cid, c["edt"]))
                except (ValueError, TypeError):
                    pass
        for m in o.get("mes_fiches") or []:
            if isinstance(m, dict) and m.get("titre") and m.get("contenu"):
                if not db.q("SELECT 1 FROM mes_fiches WHERE user_id=? AND titre=? AND cours=?", (g.user["id"], texte(m["titre"], 200), texte(m.get("cours"), 5)), un=True):
                    try:
                        json.loads(m["contenu"])
                    except (ValueError, TypeError):
                        continue
                    maintenant = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    db.ex("INSERT INTO mes_fiches(user_id, classe_id, cours, base_id, titre, matiere, contenu, partage, cree, maj) VALUES (?,?,?,?,?,?,?,0,?,?)",
                          (g.user["id"], None, texte(m.get("cours"), 5), texte(m.get("base_id"), 80), texte(m["titre"], 200), texte(m.get("matiere"), 20), m["contenu"], maintenant, maintenant))
                    n["fiches"] += 1
        H.audit("import_documents", json.dumps(n))
        flash(f"Import terminé : {n['suivi']} séance(s), {n['journal']} entrée(s) de journal, {n['planning']} case(s) de planning, {n['fiches']} fiche(s)."
              + (f" {ignorees} classe(s) du fichier ne sont pas les vôtres : ignorées." if ignorees else ""), "ok")
        return redirect(url_for("mes_documents"))
