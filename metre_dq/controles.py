"""Règles de contrôle qualité appliquées aux métrés livrés par les prestataires."""
import re

import pandas as pd

from metre_dq.simulation import OUVRAGES

DIMENSION_MAX_M = 30.0      # au-delà, une dimension de pièce est suspecte (souvent saisie en cm)
TOLERANCE_SURFACE = 0.02    # 2 % d'écart toléré entre quantité et longueur x largeur
FORMAT_NIVEAU = re.compile(r"^R[+-]\d+$")

COLONNES_METIER = ["prestataire", "projet", "batiment", "niveau", "piece",
                   "code_ouvrage", "longueur_m", "largeur_m", "quantite", "unite"]

REGLES = {
    "R01": ("Valeur manquante", "bloquante"),
    "R02": ("Code ouvrage inconnu", "bloquante"),
    "R03": ("Niveau non normalisé", "mineure"),
    "R04": ("Quantité négative ou nulle", "bloquante"),
    "R05": ("Surface incohérente avec longueur x largeur", "majeure"),
    "R06": ("Dimension aberrante (saisie en cm ?)", "majeure"),
    "R07": ("Ligne en doublon", "majeure"),
}


def _anomalie(ligne, regle, detail):
    libelle, gravite = REGLES[regle]
    return {"id_ligne": ligne["id_ligne"], "prestataire": ligne["prestataire"],
            "regle": regle, "libelle": libelle, "gravite": gravite, "detail": detail}


def controler(metres):
    """Applique toutes les règles et retourne un DataFrame d'anomalies (une ligne par anomalie)."""
    anomalies = []

    for _, l in metres.iterrows():
        unite = l["unite"]

        # R01 : champs obligatoires selon l'unité
        manquants = ["quantite"] if pd.isna(l["quantite"]) else []
        if unite in ("m2", "ml") and pd.isna(l["longueur_m"]):
            manquants.append("longueur_m")
        if unite == "m2" and pd.isna(l["largeur_m"]):
            manquants.append("largeur_m")
        if manquants:
            anomalies.append(_anomalie(l, "R01", ", ".join(manquants)))

        # R02 : code absent du référentiel
        if l["code_ouvrage"] not in OUVRAGES:
            anomalies.append(_anomalie(l, "R02", f"code '{l['code_ouvrage']}'"))

        # R03 : format de niveau attendu R+0, R+1...
        if not FORMAT_NIVEAU.match(str(l["niveau"])):
            anomalies.append(_anomalie(l, "R03", f"niveau '{l['niveau']}'"))

        # R04 : quantité négative ou nulle
        if pd.notna(l["quantite"]) and l["quantite"] <= 0:
            anomalies.append(_anomalie(l, "R04", f"quantité {l['quantite']}"))

        # R06 : dimension anormalement grande
        dims = [d for d in (l["longueur_m"], l["largeur_m"]) if pd.notna(d)]
        if any(d > DIMENSION_MAX_M for d in dims):
            anomalies.append(_anomalie(l, "R06", f"dimensions {dims}"))

        # R05 : cohérence quantité = longueur x largeur (si tout est renseigné et positif)
        elif (unite == "m2" and pd.notna(l["quantite"]) and l["quantite"] > 0
              and pd.notna(l["longueur_m"]) and pd.notna(l["largeur_m"])):
            attendu = l["longueur_m"] * l["largeur_m"]
            if abs(l["quantite"] - attendu) / attendu > TOLERANCE_SURFACE:
                anomalies.append(_anomalie(l, "R05", f"{l['quantite']} au lieu de {attendu:.2f}"))

    # R07 : doublons (même contenu métier, id différent) ; la première occurrence est conservée
    doublons = metres[metres.duplicated(subset=COLONNES_METIER, keep="first")]
    for _, l in doublons.iterrows():
        anomalies.append(_anomalie(l, "R07", "copie d'une ligne précédente"))

    colonnes = ["id_ligne", "prestataire", "regle", "libelle", "gravite", "detail"]
    return pd.DataFrame(anomalies, columns=colonnes)
