# -*- coding: utf-8 -*-
"""v2.5.7 : banque d'epreuves du secondaire (6e a Terminale), un fichier par classe charge a la demande (pedafiche/data/secondaire/)."""
import json
import threading
import unicodedata

from . import config

PAR = 100
CLASSES = [("6e", "6e", 380), ("5e", "5e", 512), ("4e", "4e", 828), ("3e", "3e", 917),
           ("2nde", "2nde", 535), ("1ere", "1\u00e8re", 646), ("Tle", "Terminale", 525)]
_CACHE = {}
_VERROU = threading.Lock()


def _dossier():
    return config.DATA / "secondaire"


def info(code):
    for c in CLASSES:
        if c[0] == code:
            return {"code": c[0], "libelle": c[1], "nb": c[2]}
    return None


def disponible():
    return any((_dossier() / ("banque-" + c[0] + ".json")).exists() for c in CLASSES)


def liste(code):
    if not info(code):
        return []
    with _VERROU:
        if code not in _CACHE:
            p = _dossier() / ("banque-" + code + ".json")
            try:
                _CACHE[code] = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return []
        return _CACHE[code]


def _sa(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if unicodedata.category(c) != "Mn").lower()


def matieres(base):
    return sorted({e.get("matiere", "") for e in base if e.get("matiere")}, key=_sa)


def filtrer(base, matiere="", q=""):
    nq = _sa(q)
    return [(i, e) for i, e in enumerate(base)
            if (not matiere or e.get("matiere") == matiere)
            and (not nq or nq in _sa(e.get("matiere", "") + " " + e.get("type", "") + " " + e.get("texte", "")))]
