"""Structure les métrés propres dans une base SQLite (modèle relationnel simple)."""
import sqlite3

from metre_dq.simulation import OUVRAGES

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS prestataire (
    id   INTEGER PRIMARY KEY,
    nom  TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS ouvrage (
    code     TEXT PRIMARY KEY,
    libelle  TEXT NOT NULL,
    unite    TEXT NOT NULL CHECK (unite IN ('m2', 'ml', 'u'))
);

CREATE TABLE IF NOT EXISTS piece (
    id        INTEGER PRIMARY KEY,
    projet    TEXT NOT NULL,
    batiment  TEXT NOT NULL,
    niveau    TEXT NOT NULL,
    nom       TEXT NOT NULL,
    UNIQUE (projet, batiment, niveau, nom)
);

CREATE TABLE IF NOT EXISTS metre (
    id_ligne        INTEGER PRIMARY KEY,
    piece_id        INTEGER NOT NULL REFERENCES piece(id),
    code_ouvrage    TEXT    NOT NULL REFERENCES ouvrage(code),
    prestataire_id  INTEGER NOT NULL REFERENCES prestataire(id),
    longueur_m      REAL,
    largeur_m       REAL,
    quantite        REAL NOT NULL CHECK (quantite > 0)
);
"""


def charger(propres, chemin="metres.db"):
    """Crée la base et y charge les lignes propres. Retourne la connexion ouverte."""
    con = sqlite3.connect(chemin)
    con.executescript(SCHEMA)
    cur = con.cursor()

    cur.executemany("INSERT OR IGNORE INTO ouvrage VALUES (?, ?, ?)",
                    [(c, lib, u) for c, (lib, u) in OUVRAGES.items()])
    cur.executemany("INSERT OR IGNORE INTO prestataire (nom) VALUES (?)",
                    [(p,) for p in sorted(propres["prestataire"].unique())])
    pieces = propres[["projet", "batiment", "niveau", "piece"]].drop_duplicates()
    cur.executemany("INSERT OR IGNORE INTO piece (projet, batiment, niveau, nom) VALUES (?, ?, ?, ?)",
                    pieces.itertuples(index=False, name=None))

    for l in propres.itertuples(index=False):
        piece_id = cur.execute("SELECT id FROM piece WHERE projet=? AND batiment=? AND niveau=? AND nom=?",
                               (l.projet, l.batiment, l.niveau, l.piece)).fetchone()[0]
        presta_id = cur.execute("SELECT id FROM prestataire WHERE nom=?", (l.prestataire,)).fetchone()[0]
        cur.execute("INSERT INTO metre VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (int(l.id_ligne), piece_id, l.code_ouvrage, presta_id,
                     None if l.longueur_m != l.longueur_m else float(l.longueur_m),
                     None if l.largeur_m != l.largeur_m else float(l.largeur_m),
                     float(l.quantite)))
    con.commit()
    return con


REQUETE_TOTAUX = """
SELECT p.projet, p.niveau, o.libelle, o.unite, ROUND(SUM(m.quantite), 2) AS quantite_totale
FROM metre m
JOIN piece p   ON p.id = m.piece_id
JOIN ouvrage o ON o.code = m.code_ouvrage
GROUP BY p.projet, p.niveau, o.libelle, o.unite
ORDER BY p.projet, p.niveau, o.libelle;
"""
