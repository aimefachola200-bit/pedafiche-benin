"""Résultats attendus des apprenant(e)s : jamais dans la colonne « Consignes » (même règle que GESCOL et SCOLARIS 2.9.19)."""
from __future__ import annotations

import re

_REP_APPRENANT = re.compile(r"^[\s\u25aa\u2022\-\u2013*]*(?:\*\*[^*\n]{1,30}\*\*\s*)?(?:[\u25aa\u2022\-\u2013]\s*)?(?:les\s+|chaque\s+|l['\u2019]\s*)?(?:[ée]l[èe]ves?|apprenant(?:\(e\))?(?:\(e\)s|s|e|es)?|r[ée]ponses?|exemples?\s+de\s+r[ée]ponses?)\b", re.I)
_PLACEHOLDER_RES = re.compile(r"^[\s\u25aa\u2022\-*]*r[ée]ponses?\s+et\s+productions?\s+attendues?\s+des\s+apprenant", re.I)


def _repartir_base(l):
    """v2.5.5 — colonne « Activités » : actions de l'enseignant(e) et consignes ; les réponses des apprenant(e)s vont dans la
    colonne « Résultats attendus » (lignes commençant par Élève(s), Apprenant(e)(s), Réponse(s))."""
    l = list(l or []) + ["", "", ""]
    a, b, c = l[0], l[1], l[2]
    if not isinstance(b, str) or not b.strip():
        return [a, b, c]
    gardees, deplacees = [], []
    for ligne in b.split("\n"):
        (deplacees if _REP_APPRENANT.match(ligne) else gardees).append(ligne)
    if not deplacees or not any(x.strip() for x in gardees):
        return [a, b, c]                       # tout est réponse d'élèves ou rien à déplacer : on ne touche à rien
    c = str(c or "")
    ajout = [x for x in deplacees if x.strip() and x.strip() not in c]
    if ajout:       # la phrase-type « Réponses et productions attendues… » est remplacée par les vrais résultats attendus
        c = "\n".join(x for x in c.split("\n") if not _PLACEHOLDER_RES.match(x))
    c2 = ("\n".join(ajout) + ("\n" + c if c.strip() else "")) if ajout else c
    return [a, "\n".join(gardees).strip("\n"), c2]


_FIN_REPONSE = re.compile(r"^(?P<c>[\u25aa\u2022\-\u2013*\s]*Dis\b.*?)\s+(?:(?:[ée]l[èe]ve\s+)?[AB]\s+)?(?P<r>(?:dit|fait)\b.*)$", re.I)
_FIN_REPONSE_A = re.compile(r"^(?P<c>[\u25aa\u2022\-\u2013*\s]*Dis\b.*?)\s+(?:[ée]l[èe]ve\s+)?[AB]\s+(?P<r>(?:dit|fait)\b.*)$", re.I)
_LIGNE_A_DIT = re.compile(r"^\s*(?:[ée]l[èe]ve\s+)?[AB]\s+(?:dit|fait)\b", re.I)
_PREMIERE_PERSONNE = re.compile(r"^[\s\u25aa\u2022\-\u2013*]*(?:J['\u2019]ai (?:appris|compris|retenu)|Je vais (?:l['\u2019]|les? |utiliser|r[ée]investir)|Nous avons appris)", re.I)
_RES_DEFAUT = [
    (("introduction", "mise en situation", "phase pr[ée]paratoire"), "\u25aa Les apprenants s'expriment sur la situation de départ et disent ce qu'ils savent déjà."),
    (("rappel", "pr[ée]requis", "[ée]mergence"), "\u25aa Les apprenants rappellent correctement les acquis antérieurs nécessaires."),
    (("r[ée]alisation", "probl[èe]me pos[ée]", "d[ée]veloppement", "activit"), "\u25aa Les apprenants observent, manipulent, échangent en groupe et dégagent les réponses attendues."),
    (("questionnaire",), "\u25aa Les apprenants répondent au questionnaire d'après ce qu'ils savent et ce qu'ils observent."),
    (("savoir construit",), "\u25aa Les apprenants formulent et notent le savoir construit."),
    (("exercice structural", "exercice mental"), "\u25aa Les apprenants produisent correctement la structure étudiée."),
    (("retour", "projection", "objectivation"), "\u25aa Les apprenants disent ce qu'ils ont appris, comment ils l'ont appris, leurs difficultés et à quelles occasions ils utiliseront leurs acquis."),
]
_REP_PHRASE = [("surmont", "dit comment il a surmonté ses difficultés"), ("difficult", "dit les difficultés rencontrées"),
               ("comment", "dit les stratégies utilisées"), ("occasion", "fait part de ses projets de réinvestissement"),
               ("feras", "fait part de ses projets de réinvestissement"), ("appris", "fait le point de son acquis")]


def _corriger_reponses(l):
    """v2.9.19 — les réponses attendues des apprenant(e)s ne restent jamais dans la colonne « Consignes » :
    - fragments « … A dit », « … fait le point de son acquis » collés aux consignes « Dis… » (retour et projection) ;
    - phrases à la première personne (« J'ai appris… », « Je vais l'utiliser… ») de l'objectivation ;
    - « Savoir construit » (EST) : le savoir est le résultat attendu, la consigne devient une consigne ;
    puis une phrase-type de résultat attendu si la case reste vide."""
    a, b, c = (list(l or []) + ["", "", ""])[:3]
    if not isinstance(b, str):
        return [a, b, c]
    phase = re.sub(r"[*\s]+", " ", str(a or "")).strip().lower()
    c = str(c or "")
    if "savoir construit" in phase and b.strip() and not c.strip():
        return [a, "\u25aa Avec les apprenants, dégage le savoir construit par la mise en commun, puis fais-le noter dans le cahier.", b.strip()]
    m0 = re.search(r"\s*L[’'](?:[ée]l[èe]ve|apprenant)s? (?:a|ont)(\*\*)?\s*$", b.split("\n")[0]) if b.strip() else None
    if m0 and not re.match(r"^[\s\u25aa\u2022\-*]*(?:\*\*)?\s*L[’'](?:[ée]l[èe]ve|apprenant)", c):     # « L'élève a » (tête de la colonne des résultats) collé à la consigne
        lg = b.split("\n"); lg[0] = lg[0][:m0.start()].rstrip() + (m0.group(1) or ""); b = "\n".join(lg)
        c = "\u25aa L'élève a :\n" + c if c.strip() else c
    if True:
        retour = bool(re.search(r"retour|projection|objectivation", phase))
        gardees, res = [], []
        for ligne in b.split("\n"):
            m = _FIN_REPONSE.match(ligne) if retour else _FIN_REPONSE_A.match(ligne)
            if m:
                gardees.append(m.group("c").rstrip())
                bas = m.group("c").lower()
                r_ = m.group("r").strip().rstrip(".")
                ph = next((t for k, t in _REP_PHRASE if k in bas), r_) if (retour and len(r_.split()) < 6) else r_
                res.append("\u25aa L'apprenant(e) " + ph + ".")
            elif _LIGNE_A_DIT.match(ligne):
                res.append("\u25aa L'apprenant(e) " + re.sub(r"^\s*(?:[ée]l[èe]ve\s+)?[AB]\s+", "", ligne.strip(), flags=re.I))
            elif retour and _PREMIERE_PERSONNE.match(ligne):
                res.append(ligne)
            else:
                gardees.append(ligne)
        if res and any(x.strip() for x in gardees):
            vus = []
            for x in res:
                if x not in vus and x.strip() not in c:
                    vus.append(x)
            b = "\n".join(gardees).strip("\n")
            c = "\n".join(vus) + ("\n" + c if c.strip() else "")
    if not c.strip() and b.strip():
        for cles, txt in _RES_DEFAUT:
            if any(re.search(k, phase) for k in cles):
                c = txt
                break
    return [a, b, c]


def repartir_ligne(l):
    return _corriger_reponses(_repartir_base(l))


def repartir(lignes):
    return [repartir_ligne(l) for l in (lignes or [])]
