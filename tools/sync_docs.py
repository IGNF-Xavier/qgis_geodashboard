"""Copie le guide du plugin dans le site de documentation : python tools/sync_docs.py

Le site ajoute au guide un sommaire et des captures d'écran, rangées dans docs/assets/img/.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
guide = (ROOT / "qgis_geodashboard_builder" / "help" / "guide.md").read_text(encoding="utf-8")

# titre exact -> (image, légende) ; l'image est insérée juste après le titre
PICTURES = {
    "### Accueil": ("accueil.png", "L'accueil"),
    "### Profils": ("profils.png", "Gestion des profils"),
    "### 1. Données": ("t1-02-donnees-lues.png", "Étape Données, après la lecture de la couche"),
    "#### Niveaux géographiques (filtre imbriqué)": ("niveaux-declaration.png", "Niveaux, étape Données"),
    "#### Rapport de qualité des données": ("rapport-qualite.png", "Rapport de qualité des données"),
    "### 2. Champs et nettoyage": ("t1-04-champs-confirmes.png", "Champs : rôles et libellés"),
    "### 3. Carte": ("t1-05-carte.png", "Composer : la carte et ses réglages"),
    "### 4. Chiffres": ("t1-06-indicateurs.png", "Composer : les réglages d'un chiffre"),
    "### 5. Graphiques": ("t1-07-graphique.png", "Composer : les réglages d'un graphique"),
    "### 6. Dashboard": ("t1-08-mise-en-page.png", "Composer : les réglages du dashboard entier"),
    "### 7. Export": ("t1-09-export.png", "Étape Exporter"),
    "## Utiliser le dossier exporté": ("t1-10-dashboard-main.png", "Un dashboard exporté"),
}

lines = guide.splitlines()
out = []
for line in lines:
    out.append(line)
    if line in PICTURES:
        name, caption = PICTURES[line]
        out += ["", f"![{caption}](assets/img/{name})"]
text = "\n".join(out) + "\n"
# la galerie des représentations termine la section « Carte »
gallery = (ROOT / "tools" / "galerie.md").read_text(encoding="utf-8")
following = "### 4. Chiffres"
assert following in text
text = text.replace(following, gallery + "\n" + following, 1)
marker = "## À quoi sert l'extension"
toc = (
    "> 📚 **Pas à pas** : [tutoriel 1](tutoriel-premier-dashboard.md), "
    "[tutoriel 2](tutoriel-tables-statistiques.md). "
    "**Index illustré** : [référence de l'éditeur](reference-editeur.md).\n\n"
    "## Sommaire\n\n* TOC\n{:toc}\n\n"
)
text = text.replace(marker, toc + marker, 1)
head = "---\ntitle: Guide utilisateur\n---\n\n"
(ROOT / "docs" / "guide.md").write_text(head + text, encoding="utf-8")
print("docs/guide.md écrit")
