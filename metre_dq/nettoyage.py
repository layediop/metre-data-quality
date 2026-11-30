"""Corrige automatiquement ce qui peut l'être, et isole le reste pour une vérification humaine."""
import pandas as pd

from metre_dq.controles import COLONNES_METIER, DIMENSION_MAX_M, controler

CORRECTION_NIVEAUX = {"RDC": "R+0", "R0": "R+0", "R1": "R+1", "1er étage": "R+1",
                      "R2": "R+2", "2e étage": "R+2", "R3": "R+3", "3e étage": "R+3"}
CORRECTION_CODES = {"CLOI": "CLO", "SOLS": "SOL", "PLAF": "PLA", "PEINT": "PEI",
                    "PLIN": "PLI", "PORTE": "POR"}


def nettoyer(metres):
    """Retourne (propres, a_verifier, journal).

    propres     : lignes corrigées, sans anomalie, prêtes à être chargées en base.
    a_verifier  : lignes qu'on ne peut pas corriger sans risque (à renvoyer au prestataire).
    journal     : trace de chaque correction (id_ligne, action, avant, après).
    """
    df = metres.copy()
    journal = []

    def tracer(id_ligne, action, avant, apres):
        journal.append({"id_ligne": id_ligne, "action": action, "avant": avant, "apres": apres})

    # 1. Doublons : on garde la première occurrence
    masque = df.duplicated(subset=COLONNES_METIER, keep="first")
    for i in df.loc[masque, "id_ligne"]:
        tracer(i, "doublon supprimé", "", "")
    df = df[~masque].copy()

    # 2. Niveaux : normalisation au format R+n
    for idx, l in df.iterrows():
        if l["niveau"] in CORRECTION_NIVEAUX:
            nouveau = CORRECTION_NIVEAUX[l["niveau"]]
            tracer(l["id_ligne"], "niveau normalisé", l["niveau"], nouveau)
            df.at[idx, "niveau"] = nouveau

    # 3. Codes ouvrage : correspondances connues
    for idx, l in df.iterrows():
        if l["code_ouvrage"] in CORRECTION_CODES:
            nouveau = CORRECTION_CODES[l["code_ouvrage"]]
            tracer(l["id_ligne"], "code corrigé", l["code_ouvrage"], nouveau)
            df.at[idx, "code_ouvrage"] = nouveau

    # 4. Dimensions saisies en centimètres : conversion en mètres
    for idx, l in df.iterrows():
        for col in ("longueur_m", "largeur_m"):
            v = df.at[idx, col]
            if pd.notna(v) and v > DIMENSION_MAX_M:
                tracer(l["id_ligne"], f"{col} converti cm -> m", v, round(v / 100, 2))
                df.at[idx, col] = round(v / 100, 2)

    # 5. Quantités recalculables à partir des dimensions (manquantes, incohérentes, ou après conversion)
    for idx, l in df.iterrows():
        q = l["quantite"]
        if pd.notna(q) and q <= 0:
            continue  # quantité négative : on ne devine pas, vérification humaine
        if l["unite"] == "m2" and pd.notna(l["longueur_m"]) and pd.notna(l["largeur_m"]):
            attendu = round(l["longueur_m"] * l["largeur_m"], 2)
        elif l["unite"] == "ml" and pd.notna(l["longueur_m"]):
            attendu = l["longueur_m"]
        else:
            continue
        if pd.isna(q) or abs(q - attendu) / attendu > 0.02:
            tracer(l["id_ligne"], "quantité recalculée", q, attendu)
            df.at[idx, "quantite"] = attendu

    # 6. Ce qui reste en anomalie part en vérification humaine
    restantes = controler(df)
    ids_a_verifier = set(restantes["id_ligne"])
    a_verifier = df[df["id_ligne"].isin(ids_a_verifier)].merge(
        restantes.groupby("id_ligne")["libelle"].agg(" ; ".join).rename("motif"),
        left_on="id_ligne", right_index=True)
    propres = df[~df["id_ligne"].isin(ids_a_verifier)].reset_index(drop=True)

    return propres, a_verifier.reset_index(drop=True), pd.DataFrame(journal)
