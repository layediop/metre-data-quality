import sqlite3

import pytest

from metre_dq.base import charger
from metre_dq.controles import controler
from metre_dq.nettoyage import nettoyer
from metre_dq.rapport import qualite_par_prestataire
from metre_dq.simulation import generer_metres

# Règle qui doit détecter chaque type d'erreur injectée
REGLE_ATTENDUE = {
    "doublon": "R07",
    "unite_cm": "R06",
    "surface_incoherente": "R05",
    "valeur_manquante": "R01",
    "niveau_format": "R03",
    "code_inconnu": "R02",
    "negatif": "R04",
}


@pytest.fixture(scope="module")
def donnees():
    return generer_metres(graine=7)


def test_donnees_sans_erreur_aucune_anomalie():
    metres, verite = generer_metres(graine=7)
    propres = metres[~metres["id_ligne"].isin(verite.index)]
    # On retire aussi les originaux des doublons, qui sont propres
    assert controler(propres.drop_duplicates(subset=propres.columns[1:])).empty


def test_chaque_erreur_injectee_est_detectee(donnees):
    metres, verite = donnees
    anomalies = controler(metres)
    for id_ligne, type_erreur in verite.items():
        regles = set(anomalies.loc[anomalies["id_ligne"] == id_ligne, "regle"])
        assert REGLE_ATTENDUE[type_erreur] in regles, f"ligne {id_ligne} ({type_erreur}) non détectée"


def test_apres_nettoyage_plus_aucune_anomalie(donnees):
    metres, _ = donnees
    propres, _, _ = nettoyer(metres)
    assert controler(propres).empty


def test_negatifs_envoyes_en_verification(donnees):
    metres, verite = donnees
    _, a_verifier, _ = nettoyer(metres)
    ids_negatifs = set(verite[verite == "negatif"].index)
    assert ids_negatifs <= set(a_verifier["id_ligne"])


def test_conversion_cm_en_m(donnees):
    metres, verite = donnees
    propres, _, _ = nettoyer(metres)
    ids_cm = verite[verite == "unite_cm"].index
    lignes = propres[propres["id_ligne"].isin(ids_cm)]
    assert not lignes.empty
    assert (lignes["longueur_m"] <= 40).all()


def test_chargement_base(donnees, tmp_path):
    metres, _ = donnees
    propres, _, _ = nettoyer(metres)
    con = charger(propres, tmp_path / "test.db")
    assert con.execute("SELECT COUNT(*) FROM metre").fetchone()[0] == len(propres)
    # Une quantité négative doit être refusée par la base
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO metre VALUES (999999, 1, 'CLO', 1, 1, 1, -5)")
    con.close()


def test_prestataire_c_le_moins_fiable(donnees):
    metres, _ = donnees
    synthese, _ = qualite_par_prestataire(metres, controler(metres))
    assert synthese["taux_anomalie_%"].idxmax() == "Prestataire C"
