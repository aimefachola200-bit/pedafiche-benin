# -*- coding: utf-8 -*-
"""v2.5.8 : mise a jour automatique des DONNEES de l'application (epreuves du secondaire, fiches, resumes, programmes...)
sans reinstaller l'APK ou l'installateur Windows.

Principe : l'application (installee) regarde de temps en temps sur GitHub si une version plus recente a ete publiee
(MAJ-DONNEES.json). Si oui, elle copie ses donnees actuelles dans un dossier de travail, remplace UNIQUEMENT les fichiers qui ont
change (controle SHA-256 de chacun), puis marque ce dossier comme actif. Au lancement suivant, config.DATA pointe sur ce dossier.
Aucun code n'est remplace : en cas de doute (fichier corrompu, Internet coupe), l'application garde ses donnees d'origine.
Les comptes, fiches personnelles et notes (base de donnees) ne sont jamais touches."""
import hashlib
import json
import os
import shutil
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

DEPOT = os.environ.get("PEDAFICHE_DEPOT_MAJ", "aimefachola200-bit/pedafiche-benin")
INTERVALLE = 6 * 3600
REPRISE = 600
_verrou = threading.Lock()
_etat = {"dernier": ""}


def num(v):
    out = []
    for x in str(v or "").lstrip("vV").split("."):
        try:
            out.append(int(x))
        except ValueError:
            out.append(0)
    return out


def plus_recente(a, b):
    x, y = num(a), num(b)
    n = max(len(x), len(y))
    return x + [0] * (n - len(x)) > y + [0] * (n - len(y))


def racine():
    db = os.environ.get("PEDAFICHE_DB") or str(Path(__file__).resolve().parent.parent / "instance" / "pedafiche.db")
    return Path(os.path.dirname(db)) / "maj_donnees"


def _lire(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _ecrire(p, d):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(d), encoding="utf-8")
    os.replace(tmp, p)


def version_installee():
    from . import __version__
    return __version__


def dossier_actif(donnees_installees=None):
    """Dossier des donnees mises a jour s'il est complet et plus recent que l'installation ; sinon None."""
    try:
        r = racine()
        v = _lire(r / "actif.json").get("version")
        if not v or not plus_recente(v, version_installee()):
            return None
        d = r / str(v) / "data"
        return d if (d / ".complet").exists() else None
    except Exception:  # noqa: BLE001  - en cas de doute : donnees d'origine
        return None


def etat():
    r = racine()
    a = _lire(r / "actif.json")
    return {"installee": version_installee(), "donnees": a.get("version") if dossier_actif() else None,
            "verifie": _lire(r / "etat.json").get("verifie"), "dernier": _lire(r / "etat.json").get("dernier", ""),
            "encours": _verrou.locked()}


def _url(fichier):
    return "https://github.com/%s/releases/latest/download/%s" % (DEPOT, fichier)


def _url_brut(version, rel):
    return "https://raw.githubusercontent.com/%s/v%s/pedafiche/data/%s" % (DEPOT, version, urllib.parse.quote(rel))


def _http(url, tmax=25):
    if not url.startswith(("https://github.com/", "https://raw.githubusercontent.com/")):
        raise ValueError("adresse refusee")
    req = urllib.request.Request(url, headers={"User-Agent": "PedaFiche-maj/" + str(version_installee())})
    return urllib.request.urlopen(req, timeout=tmax)


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()


def _chemin_sur(rel):
    p = os.path.normpath(rel)
    return not (p.startswith(("..", "/", "\\")) or os.path.isabs(p) or ":" in p)


def _noter(**k):
    r = racine()
    d = _lire(r / "etat.json")
    d.update(k)
    _ecrire(r / "etat.json", d)


def verifier(donnees_actuelles, attendre=0):
    """Une verification complete. `donnees_actuelles` : dossier de donnees en cours d'utilisation. Retourne un texte d'etat."""
    if not _verrou.acquire(blocking=attendre > 0, timeout=attendre if attendre > 0 else -1):
        return "verification en cours, patientez un instant"
    try:
        info = json.loads(_http(_url("MAJ-DONNEES.json")).read(5_000_000).decode("utf-8"))
        v = str(info["version"])
        fichiers = info["fichiers"]
        _noter(verifie=time.time())
        if not plus_recente(v, version_installee()):
            return "a jour"
        r = racine()
        if _lire(r / "actif.json").get("version") == v and (r / v / "data" / ".complet").exists():
            return "prete : redemarrez l'application"
        r.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(dir=r, prefix="tmp"))
        try:
            dest = tmp / "data"
            shutil.copytree(donnees_actuelles, dest)
            n = 0
            for rel, (sha, _taille) in fichiers.items():
                if not _chemin_sur(rel):
                    raise ValueError("chemin dangereux")
                cible = dest / rel
                if cible.exists() and _sha(cible) == sha:
                    continue
                cible.parent.mkdir(parents=True, exist_ok=True)
                brut = _http(_url_brut(v, rel), tmax=60).read()
                if hashlib.sha256(brut).hexdigest() != sha:
                    raise ValueError("fichier corrompu : " + rel)
                cible.write_bytes(brut)
                n += 1
            (dest / ".complet").write_text("ok", encoding="utf-8")
            final = r / v
            shutil.rmtree(final, ignore_errors=True)
            final.mkdir(parents=True)
            os.replace(dest, final / "data")
            _ecrire(r / "actif.json", {"version": v})
            for d in r.iterdir():                                       # menage : anciennes versions
                if d.is_dir() and d.name not in (v, tmp.name) and not d.name.startswith("tmp"):
                    shutil.rmtree(d, ignore_errors=True)
            return "prete : %d fichier(s) mis a jour, redemarrez l'application" % n
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    finally:
        _verrou.release()


def lancer(donnees_actuelles):
    """Verification en arriere-plan (une fois au demarrage, puis toutes les 6 h). Jamais pendant les tests."""
    if os.environ.get("PEDAFICHE_MAJ_AUTO") == "0":
        return

    def boucle():
        time.sleep(20)
        while True:
            pause = INTERVALLE
            try:
                _etat["dernier"] = verifier(donnees_actuelles)
                _noter(dernier=_etat["dernier"])
            except Exception as e:  # noqa: BLE001  - pas d'Internet, depot injoignable : on reessaiera bientot
                pause = REPRISE
                _etat["dernier"] = "indisponible (" + e.__class__.__name__ + ")"
            time.sleep(pause)
    threading.Thread(target=boucle, name="maj-donnees", daemon=True).start()
