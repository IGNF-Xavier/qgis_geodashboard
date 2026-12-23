"""Copie le guide du plugin dans le site de documentation : python tools/sync_docs.py

Le site ajoute au guide un sommaire et des captures d'écran, rangées dans docs/assets/img/.
"""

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
    "#### Rapport de qualité des données": ("rapport-qualite.png", "Rapport de qualité des données"),
    "### 2. Champs et nettoyage": ("t1-04-champs-confirmes.png", "Champs : rôles et libellés"),
    "### 3. Carte": ("t1-05-carte.png", "Composer : la carte et ses réglages"),
    "### 4. Chiffres": ("t1-06-indicateurs.png", "Composer : les réglages d'un chiffre"),
    "### 5. Graphiques": ("t1-07-graphique.png", "Composer : les réglages d'un graphique"),
    "### 6. Dashboard": ("t1-08-mise-en-page.png", "Composer : les réglages du dashboard entier"),
    "### 7. Export": ("t1-09-export.png", "Étape Exporter"),
    "#### Comparer des cartes": ("cartes-comparees.png", "Trois cartes comparées : deux années, un taux"),
    "## Utiliser le dossier exporté": ("t1-10-dashboard-main.png", "Un dashboard exporté"),
    "## Couches statistiques décrites par un profil": (
        "t2-dashboard-main.png", "Un dashboard proposé à partir de tables statistiques (exemple fictif)"),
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
before("## Ce qui quitte votre poste", "Le menu « ⋯ » d'une tuile réunit ses exports :\n\n"
       "![Menu d'export d'un graphique](assets/img/menu-export.png)")
after("**Glisser un champ.**", "![Un champ glissé sur l'aperçu : le menu propose ce qu'on peut en faire]"
      "(assets/img/champ-glisse.png)")
after("**Générer en série.**", figures(("export-serie.png", "Le champ de la série, à l'étape Exporter"),
                                      ("serie-index.png", "La page qui liste les dashboards produits")))
after("**Chercher et comparer une entité.**", figures(("recherche.png", "La recherche par nom"),
                                                     ("fiche-entite.png", "La fiche d'une commune")))
after("Avec des niveaux géographiques, le bouton **Fiche**",
      "![La fiche d'une région, classée parmi les régions](assets/img/fiche-territoire.png)")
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
