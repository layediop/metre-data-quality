"""Génère des métrés simulés livrés par plusieurs prestataires, avec des erreurs volontaires.

Les données sont entièrement fictives : elles servent à tester une chaîne de contrôle qualité.
"""
import numpy as np
import pandas as pd

# Référentiel des ouvrages : code -> (libellé, unité)
OUVRAGES = {
    "CLO": ("Cloison", "m2"),
    "SOL": ("Revêtement de sol", "m2"),
    "PLA": ("Faux plafond", "m2"),
    "PEI": ("Peinture murale", "m2"),
    "PLI": ("Plinthe", "ml"),
    "POR": ("Porte", "u"),
}

NIVEAUX = ["R+0", "R+1", "R+2", "R+3"]

# Taux d'erreur de chaque prestataire (part des lignes qui contiennent une erreur)
TAUX_ERREUR = {"Prestataire A": 0.03, "Prestataire B": 0.10, "Prestataire C": 0.20}

TYPES_ERREUR = [
    "doublon",
    "unite_cm",
    "surface_incoherente",
    "valeur_manquante",
    "niveau_format",
    "code_inconnu",
    "negatif",
]


def _ligne_propre(rng, prestataire, projet, niveau, num_piece, code):
    """Crée une ligne de métré correcte."""
    unite = OUVRAGES[code][1]
    longueur = largeur = np.nan
    if unite == "m2":
        longueur = round(rng.uniform(2.5, 12.0), 2)
        largeur = round(rng.uniform(2.5, 8.0), 2) if code in ("SOL", "PLA") else round(rng.uniform(2.5, 3.0), 2)
        quantite = round(longueur * largeur, 2)
    elif unite == "ml":
        longueur = round(rng.uniform(8.0, 25.0), 2)
        quantite = longueur
    else:
        quantite = float(rng.integers(1, 4))
    return {
        "prestataire": prestataire,
        "projet": projet,
        "batiment": "Bât. " + projet[-1],
        "niveau": niveau,
        "piece": f"Pièce {num_piece:02d}",
        "code_ouvrage": code,
        "longueur_m": longueur,
        "largeur_m": largeur,
        "quantite": quantite,
        "unite": unite,
    }


def _injecter(rng, ligne, type_erreur):
    """Applique une erreur à une ligne (sauf le doublon, géré à part)."""
    ligne = dict(ligne)
    if type_erreur == "unite_cm":
        # Le prestataire a saisi les dimensions en centimètres
        if ligne["unite"] == "u":
            return None
        ligne["longueur_m"] = round(ligne["longueur_m"] * 100, 2)
        if ligne["unite"] == "m2":
            ligne["largeur_m"] = round(ligne["largeur_m"] * 100, 2)
            ligne["quantite"] = round(ligne["longueur_m"] * ligne["largeur_m"], 2)
        else:
            ligne["quantite"] = ligne["longueur_m"]
    elif type_erreur == "surface_incoherente":
        if ligne["unite"] != "m2":
            return None
        ligne["quantite"] = round(ligne["quantite"] * rng.choice([0.6, 0.8, 1.25, 1.5]), 2)
    elif type_erreur == "valeur_manquante":
        ligne["quantite"] = np.nan
    elif type_erreur == "niveau_format":
        ligne["niveau"] = {"R+0": "RDC", "R+1": "R1", "R+2": "2e étage", "R+3": "R3"}[ligne["niveau"]]
    elif type_erreur == "code_inconnu":
        ligne["code_ouvrage"] = {"CLO": "CLOI", "SOL": "SOLS", "PLA": "PLAF", "PEI": "PEINT",
                                 "PLI": "PLIN", "POR": "PORTE"}[ligne["code_ouvrage"]]
    elif type_erreur == "negatif":
        ligne["quantite"] = -abs(ligne["quantite"])
    return ligne


def generer_metres(n_pieces_par_niveau=8, graine=42):
    """Retourne (metres, verite).

    metres : DataFrame des lignes livrées par les prestataires.
    verite : Series id_ligne -> type d'erreur injectée (sert uniquement aux tests).
    """
    rng = np.random.default_rng(graine)
    lignes, erreurs = [], []
    projets = {"Prestataire A": "Projet 1", "Prestataire B": "Projet 2", "Prestataire C": "Projet 3"}

    for prestataire, projet in projets.items():
        taux = TAUX_ERREUR[prestataire]
        for niveau in NIVEAUX:
            for num in range(1, n_pieces_par_niveau + 1):
                for code in OUVRAGES:
                    ligne = _ligne_propre(rng, prestataire, projet, niveau, num, code)
                    erreur = None
                    if rng.random() < taux:
                        type_erreur = rng.choice(TYPES_ERREUR)
                        if type_erreur == "doublon":
                            lignes.append(ligne)
                            erreurs.append(None)
                            erreur = "doublon"
                        else:
                            modifiee = _injecter(rng, ligne, type_erreur)
                            if modifiee is not None:
                                ligne, erreur = modifiee, type_erreur
                    lignes.append(ligne)
                    erreurs.append(erreur)

    metres = pd.DataFrame(lignes)
    metres.insert(0, "id_ligne", range(1, len(metres) + 1))
    verite = pd.Series(erreurs, index=metres["id_ligne"], name="erreur_injectee").dropna()
    return metres, verite


if __name__ == "__main__":
    m, v = generer_metres()
    print(m.head(10).to_string())
    print(f"\n{len(m)} lignes, {len(v)} erreurs injectées")
    print(v.value_counts().to_string())
