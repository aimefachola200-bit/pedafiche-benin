"""Réglages de l'application (surchargeables par variables d'environnement)."""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent
DATA = RACINE / "data"
DATA_INSTALLEES = DATA
try:                                  # v2.5.8 : contenus mis a jour automatiquement (voir maj_donnees.py)
    from . import maj_donnees as _maj
    DATA = _maj.dossier_actif() or DATA
except Exception:                     # noqa: BLE001  - en cas de doute : donnees d'origine
    pass
ANNEE = os.environ.get("PEDAFICHE_ANNEE", "2026-2027")
DB = os.environ.get("PEDAFICHE_DB", str(RACINE.parent / "instance" / "pedafiche.db"))
SECRET_KEY = os.environ.get("PEDAFICHE_SECRET", "changer-cette-cle-en-production")

# Mention « Conception » imprimée en pied de chaque fiche, résumé et épreuve.
CONCEPTEUR = os.environ.get("PEDAFICHE_CONCEPTEUR", "Maître Aimé FACHOLA")
CONCEPTEUR_TEL = os.environ.get("PEDAFICHE_CONCEPTEUR_TEL", "+229 01 96 51 03 33")


def secondaire() -> bool:           # utilisé par la banque d'épreuves d'EPS
    return False
