# -*- coding: utf-8 -*-
"""Fabrique MAJ-DONNEES.json : liste des fichiers de pedafiche/data/ (empreinte SHA-256 et taille) pour la mise a jour automatique.
Utilisation : python scripts/fabriquer_maj_donnees.py <dossier_de_sortie>   (la version est celle de pedafiche/__init__.py)"""
import hashlib
import json
import os
import re
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(RACINE, "pedafiche", "data")


def version():
    return re.search(r'__version__ = "([\d.]+)"', open(os.path.join(RACINE, "pedafiche", "__init__.py"), encoding="utf-8").read()).group(1)


def manifeste():
    fichiers = {}
    for dossier, _, noms in os.walk(DATA):
        for n in noms:
            p = os.path.join(dossier, n)
            rel = os.path.relpath(p, DATA).replace(os.sep, "/")
            if n.startswith(".") or "__pycache__" in rel or n.endswith((".pyc", ".tmp")):
                continue
            with open(p, "rb") as f:
                fichiers[rel] = [hashlib.sha256(f.read()).hexdigest(), os.path.getsize(p)]
    return {"version": version(), "fichiers": dict(sorted(fichiers.items()))}


if __name__ == "__main__":
    sortie = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RACINE, "sortie_maj")
    os.makedirs(sortie, exist_ok=True)
    m = manifeste()
    with open(os.path.join(sortie, "MAJ-DONNEES.json"), "w", encoding="utf-8") as f:
        json.dump(m, f, separators=(",", ":"))
    print("MAJ-DONNEES.json :", m["version"], len(m["fichiers"]), "fichiers")
