"""Met le guide du plugin dans le site de documentation : python tools/sync_docs.py

Le volet d'aide garde un seul guide. Le site le découpe en chapitres, ajoute les captures
(docs/assets/img/) et laisse de côté ce qui a sa propre page (installation, dashboard exporté, profils).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
guide = (ROOT / "qgis_geodashboard_builder" / "help" / "guide.md").read_text(encoding="utf-8")

# titre exact -> (image, légende) ; l'image est insérée juste après le titre
PICTURES = {
    "#### Décrire ses données (facultatif)": ("description-donnees.png",
                                              "Le bloc « Description des données » de la page « Données »"),
    "### Accueil": ("accueil.png", "L'accueil"),
    "### Profils": ("profils.png", "Gestion des profils"),
    "### 1. Données": ("t1-02-donnees-lues.png", "Étape Données, après la lecture de la couche"),
    "#### Niveaux géographiques (filtre imbriqué)": ("niveaux-declaration.png", "Niveaux, étape Données"),
    "#### Champs calculés et totaux de tables liées": ("champs-calcules.png",
        "Une expression et le total d'une table liée"),
    "#### Rapport de qualité des données": ("rapport-qualite.png", "Rapport de qualité des données"),
    "### 2. Champs et nettoyage": ("t1-04-champs-confirmes.png", "Champs : rôles et libellés"),
    "### 3. Carte": ("t1-05-carte.png", "Composer : la carte et ses réglages"),
    "### 4. Chiffres": ("t1-06-indicateurs.png", "Composer : les réglages d'un chiffre"),
    "### 5. Graphiques": ("t1-07-graphique.png", "Composer : les réglages d'un graphique"),
    "### 6. Dashboard": ("t1-08-mise-en-page.png", "Composer : les réglages du dashboard entier"),
    "### 7. Export": ("t1-09-export.png", "Étape Exporter"),
    "#### Comparer des cartes": ("cartes-comparees.png", "Trois cartes comparées : deux années, un taux"),
    "#### Cliquer pour filtrer": ("clic-filtre.png",
                                  "Une région cliquée : la page est filtrée, les autres barres restent"),
}

lines = guide.splitlines()
out = []
for line in lines:
    out.append(line)
    if line in PICTURES:
        name, caption = PICTURES[line]
        out += ["", f"![{caption}](assets/img/{name})"]
text = "\n".join(out) + "\n"


def before(heading: str, block: str) -> None:
    """Insère un bloc à la fin de la section qui précède ce titre."""
    global text
    mark = "\n" + heading + "\n"
    assert mark in text, heading
    text = text.replace(mark, "\n" + block.rstrip() + "\n" + mark, 1)


def figures(*images: tuple[str, str]) -> str:
    items = "".join(
        f'<figure>\n<a href="assets/img/{name}"><img src="assets/img/{name}" alt="{caption}" loading="lazy">'
        f"</a>\n<figcaption>{caption}</figcaption>\n</figure>\n" for name, caption in images)
    return f'<div class="galerie">\n{items}</div>'


def after(start: str, block: str) -> None:
    """Insère un bloc après le paragraphe qui commence ainsi."""
    global text
    at = text.index("\n" + start) + 1
    end = text.index("\n\n", at)
    text = text[:end] + "\n\n" + block.rstrip() + text[end:]


def read(name: str) -> str:
    return (ROOT / "tools" / name).read_text(encoding="utf-8")


before("### 4. Chiffres", read("galerie.md"))                    # fin de la section « Carte »
before("### 6. Dashboard", read("galerie_graphiques.md"))        # fin de la section « Graphiques »
before("### 2. Champs et nettoyage", "L'assistant des niveaux géographiques :\n\n" + figures(
    ("assistant-couches.png", "1. Les couches"), ("assistant-rattachements.png", "2. Les rattachements"),
    ("assistant-valeurs.png", "3. Les valeurs à ne pas additionner"),
    ("assistant-verification.png", "4. La vérification")))
after("**Glisser un champ.**", "![Un champ glissé sur l'aperçu : le menu propose ce qu'on peut en faire]"
      "(assets/img/champ-glisse.png)")
after("**Générer en série.**", figures(("export-serie.png", "Le champ de la série, à l'étape Exporter"),
                                      ("serie-index.png", "La page qui liste les dashboards produits")))
def cut(start: str, end: str) -> str:
    """Le texte depuis le titre `start` jusqu'au titre `end` (exclu)."""
    a = text.index("\n" + start + "\n") + 1
    b = text.index("\n" + end + "\n", a) + 1
    return text[a:b].rstrip() + "\n"


def promote(part: str) -> str:
    """Remonte d'un niveau les titres de niveau 3 et 4."""
    return re.sub(r"(?m)^#(#{2,})(?= )", r"\1", part)


def page(name: str, title: str, *parts: str) -> None:
    body = "\n".join(part.rstrip() + "\n" for part in parts)
    head = f"---\ntitle: {title}\n---\n\n"
    (ROOT / "docs" / f"{name}.md").write_text(head + body, encoding="utf-8")


def alone(part: str) -> str:
    """Un chapitre d'une seule section : son titre devient celui de la page."""
    return promote(promote(part.split("\n", 1)[1].lstrip("\n")))


intro = text[:text.index("\n## À quoi sert l'extension\n")].rstrip() + "\n\n" + (
    "> **Pas à pas** : [tutoriel 1](tutoriel-premier-dashboard.md), "
    "[tutoriel 2](tutoriel-tables-statistiques.md). "
    "**Un réglage précis** : [aide-mémoire](reference-editeur.md).\n")
intro = intro.replace("# Guide utilisateur\n", "# Guide : prise en main\n", 1)
chapters = """## Les chapitres

| Chapitre | On y trouve |
|---|---|
| [Données et champs](guide-donnees.md) | lire la couche, niveaux, rôles, valeurs manquantes, qualité |
| [La carte](guide-carte.md) | variable, représentations, classification, couches superposées |
| [Chiffres et graphiques](guide-chiffres-graphiques.md) | chiffres clés, évolution, types de graphiques |
| [Mise en page et export](guide-mise-en-page.md) | onglets, filtres, grille, impression, export, séries |
"""
screen = promote(cut("## Utilisation", "### 1. Données").split("\n", 1)[1].lstrip("\n"))
page("guide", "Guide : prise en main", intro, cut("## À quoi sert l'extension", "## Installation"),
     chapters, screen)
page("guide-donnees", "Données et champs", "# Données et champs\n",
     promote(cut("### 1. Données", "### 3. Carte")))
page("guide-carte", "La carte", "# La carte\n", alone(cut("### 3. Carte", "### 4. Chiffres")))
page("guide-chiffres-graphiques", "Chiffres et graphiques", "# Chiffres et graphiques\n",
     promote(cut("### 4. Chiffres", "### 6. Dashboard")))
page("guide-mise-en-page", "Mise en page et export", "# Mise en page et export\n",
     promote(cut("### 6. Dashboard", "## Utiliser le dossier exporté")))
limits = text[text.index("\n## Ce qui quitte votre poste\n") + 1:text.index("\n## Couches statistiques")]
page("faq", "Questions, limites et dépannage", "# Questions, limites et dépannage\n", read("faq.md"), limits)
print("chapitres du guide et page des questions écrits")
