# Contrôle qualité de métrés BTP – metre-data-quality

![CI](https://github.com/layediop/metre-data-quality/actions/workflows/ci.yml/badge.svg)

Chaîne Python qui **contrôle, corrige et structure des métrés** livrés par plusieurs prestataires, avant leur exploitation (chiffrage, reporting, entraînement de modèles).

> ⚠️ **Les données sont entièrement simulées.** Projet personnel réalisé pour comprendre les enjeux de qualité des données en bureau d'études BTP. Aucune donnée réelle d'entreprise n'est utilisée.

## Le problème

Des métrés réalisés sur plans PDF arrivent de plusieurs prestataires, avec des erreurs fréquentes : dimensions saisies en centimètres, surfaces fausses, doublons, niveaux mal écrits, codes d'ouvrage inconnus, valeurs manquantes. Exploitées telles quelles, ces erreurs faussent les quantités, les chiffrages et les modèles d'IA.

## Ce que fait le projet

| Étape | Module | Rôle |
|---|---|---|
| 1. Simulation | `simulation.py` | Génère 581 lignes de métrés (3 prestataires, 4 niveaux, 6 types d'ouvrage) avec des erreurs volontaires |
| 2. Contrôle | `controles.py` | Applique 7 règles qualité et classe chaque anomalie par gravité |
| 3. Nettoyage | `nettoyage.py` | Corrige automatiquement ce qui est sûr, isole le reste pour vérification humaine, trace chaque correction |
| 4. Structuration | `base.py` | Charge les données propres dans une base SQLite relationnelle (prestataire, ouvrage, pièce, métré) avec contraintes |
| 5. Rapport | `rapport.py` | Taux d'anomalie par prestataire, graphique, totaux de quantités par niveau |

### Les 7 règles de contrôle

| Règle | Contrôle | Gravité | Traitement |
|---|---|---|---|
| R01 | Valeur manquante | bloquante | recalculée si possible, sinon vérification |
| R02 | Code ouvrage inconnu | bloquante | correspondance connue (ex : CLOI → CLO) |
| R03 | Niveau non normalisé (RDC, R1…) | mineure | normalisé au format R+n |
| R04 | Quantité négative ou nulle | bloquante | **renvoyée au prestataire** (pas de correction devinée) |
| R05 | Surface ≠ longueur × largeur | majeure | recalculée |
| R06 | Dimension aberrante (> 30 m, saisie en cm ?) | majeure | convertie cm → m |
| R07 | Doublon | majeure | supprimé |

## Résultats

```
               lignes_livrees  lignes_en_anomalie  taux_anomalie_%
Prestataire A             193                   4              2.1
Prestataire B             194                  20             10.3
Prestataire C             194                  28             14.4

Corrections automatiques : 56
Lignes chargées en base  : 566
Lignes à vérifier        : 10 (renvoyées au prestataire)
```

![Anomalies par prestataire](docs/anomalies_par_prestataire.png)

Le rapport permet de **repérer les limites des livrables externes** : ici, le prestataire C concentre le plus d'erreurs, ce qui justifie un échange avec lui sur sa méthode de saisie.

## Tests automatisés (CI)

À chaque modification, GitHub Actions vérifie que :
- des données sans erreur ne déclenchent **aucune** anomalie (pas de faux positif) ;
- **chaque** erreur injectée est détectée par la bonne règle ;
- après nettoyage, il ne reste **plus aucune** anomalie dans les données chargées ;
- les quantités négatives partent bien en vérification humaine ;
- la base refuse une quantité négative (contrainte SQL) ;
- le prestataire le moins fiable est correctement identifié.

## Lancer le projet

```bash
pip install -r requirements.txt
python -m pytest -v          # tests
python -m metre_dq.rapport   # chaîne complète -> dossier sorties/
```

Fichiers produits dans `sorties/` : `anomalies.csv`, `journal_corrections.csv`, `a_verifier_prestataires.csv`, `totaux_par_niveau.csv`, `metres.db`, graphique.

## Limites et pistes

- Les métrés sont simulés : sur des données réelles, l'extraction depuis les plans PDF serait une étape à part entière.
- Les seuils (30 m, 2 % de tolérance) sont des hypothèses à valider avec le bureau d'études.
- Pistes : contrôle de cohérence entre pièces voisines, tableau de bord Power BI branché sur la base, suivi de la qualité dans le temps.

## Outils

Python · Pandas · SQLite (SQL) · Matplotlib · pytest · GitHub Actions

---
Abdoulaye DIOP · Data Analyst · [LinkedIn](https://www.linkedin.com/in/abdoulaye~diop)
