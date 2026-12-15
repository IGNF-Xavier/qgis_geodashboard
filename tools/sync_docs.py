"""Copie le guide du plugin dans le site de documentation : python tools/sync_docs.py

Le site ajoute au guide un sommaire et des captures d'écran, rangées dans docs/assets/img/.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
guide = (ROOT / "qgis_geodashboard_builder" / "help" / "guide.md").read_text(encoding="utf-8")

# titre exact -> (image, légende) ; l'image est insérée juste après le titre
PICTURES = {
    "### 1. Données": ("t1-02-donnees-lues.png", "Section Données, après la lecture de la couche"),
    "### 2. Champs": ("t1-04-champs-confirmes.png", "Section Champs : rôles confirmés et libellés"),
    "### 3. Carte et dashboard": ("t1-05-carte.png", "Section Carte et dashboard"),
    "### 4. Cartes d'indicateurs": ("t1-06-indicateurs.png", "Section Cartes d'indicateurs"),
    "### 5. Graphiques": ("t1-07-graphique.png", "Section Graphiques"),
    "### 6. Mise en page": ("t1-08-mise-en-page.png", "Section Mise en page"),
    "### 7. Export": ("t1-09-export.png", "Section Export"),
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
