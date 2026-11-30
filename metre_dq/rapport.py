"""Exécute toute la chaîne et produit un rapport de qualité par prestataire.

Usage : python -m metre_dq.rapport
"""
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from metre_dq.base import REQUETE_TOTAUX, charger  # noqa: E402
from metre_dq.controles import controler  # noqa: E402
from metre_dq.nettoyage import nettoyer  # noqa: E402
from metre_dq.simulation import generer_metres  # noqa: E402

SORTIE = Path("sorties")


def qualite_par_prestataire(metres, anomalies):
    """Taux de lignes en anomalie par prestataire, et détail par règle."""
    lignes = metres.groupby("prestataire").size().rename("lignes_livrees")
    en_anomalie = anomalies.groupby("prestataire")["id_ligne"].nunique().rename("lignes_en_anomalie")
    synthese = pd.concat([lignes, en_anomalie], axis=1).fillna(0).astype(int)
    synthese["taux_anomalie_%"] = (100 * synthese["lignes_en_anomalie"] / synthese["lignes_livrees"]).round(1)
    detail = anomalies.pivot_table(index="prestataire", columns="libelle", values="id_ligne",
                                   aggfunc="count", fill_value=0)
    return synthese, detail


def main():
    SORTIE.mkdir(exist_ok=True)
    metres, _ = generer_metres()
    anomalies = controler(metres)
    propres, a_verifier, journal = nettoyer(metres)
    synthese, detail = qualite_par_prestataire(metres, anomalies)

    chemin_db = SORTIE / "metres.db"
    chemin_db.unlink(missing_ok=True)
    con = charger(propres, chemin_db)
    totaux = pd.read_sql_query(REQUETE_TOTAUX, con)
    con.close()

    anomalies.to_csv(SORTIE / "anomalies.csv", index=False)
    journal.to_csv(SORTIE / "journal_corrections.csv", index=False)
    a_verifier.to_csv(SORTIE / "a_verifier_prestataires.csv", index=False)
    totaux.to_csv(SORTIE / "totaux_par_niveau.csv", index=False)

    ax = detail.plot(kind="barh", stacked=True, figsize=(11, 4))
    ax.set_xlabel("Nombre d'anomalies")
    ax.set_ylabel("")
    ax.set_title("Anomalies détectées par prestataire et par règle")
    ax.legend(fontsize=8, loc="center left", bbox_to_anchor=(1.01, 0.5))
    plt.tight_layout()
    plt.savefig(SORTIE / "anomalies_par_prestataire.png", dpi=120)

    print("=== Qualité des livrables par prestataire ===")
    print(synthese.to_string())
    print(f"\nLignes livrées           : {len(metres)}")
    print(f"Anomalies détectées      : {len(anomalies)}")
    print(f"Corrections automatiques : {len(journal)}")
    print(f"Lignes chargées en base  : {len(propres)}")
    print(f"Lignes à vérifier        : {len(a_verifier)} (renvoyées au prestataire)")
    print(f"\nFichiers générés dans le dossier '{SORTIE}/'")


if __name__ == "__main__":
    main()
