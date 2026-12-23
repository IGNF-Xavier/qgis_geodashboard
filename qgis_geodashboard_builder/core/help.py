"""Aide intégrée : découpe du guide (Markdown) en chapitres, recherche et lien avec les sections de l'éditeur.

Le guide est le fichier `help/guide.md` du plugin. Les chapitres sont les titres `##` et `###` ; le volet
d'aide affiche celui de la section ouverte, ou celui que l'on choisit ou cherche."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .i18n import language, tr

HELP = Path(__file__).resolve().parents[1] / "help"
GUIDE = HELP / ("guide.md" if language() == "fr" else f"guide.{language()}.md")
MAX_RESULTS = 12

# section de l'éditeur (même ordre que `wizard_dialog.SECTIONS`) → début du titre du chapitre du guide
SECTION_TOPICS = (tr("1. Données"), tr("2. Champs"), tr("3. Carte"), tr("4. Chiffres"), tr("5. Graphiques"),
                  tr("6. Dashboard"), tr("7. Export"))


@dataclass(frozen=True)
class Chapter:
    level: int
    title: str
    body: str                  # Markdown, titre compris, sous-chapitres compris


def read_guide(path: str | Path = GUIDE) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return "# Aide\n\nLe guide n'est pas installé avec cette copie du plugin."


def chapters(markdown: str) -> list[Chapter]:
    """Chapitres `##` et `###` dans l'ordre du guide ; un `##` contient ses `###`."""
    lines = markdown.splitlines()
    marks = [(i, len(m.group(1)), m.group(2).strip()) for i, line in enumerate(lines)
             if (m := re.match(r"^(#{2,3}) (.+)$", line))]
    out = []
    for n, (start, level, title) in enumerate(marks):
        end = next((s for s, lv, _t in marks[n + 1:] if lv <= level), len(lines))
        out.append(Chapter(level, title, "\n".join(lines[start:end]).strip() + "\n"))
    return out


def for_section(markdown: str, section: int) -> Chapter | None:
    """Chapitre du guide pour la section d'éditeur `section` (0 = Données…)."""
    if not 0 <= section < len(SECTION_TOPICS):
        return None
    prefix = SECTION_TOPICS[section]
    return next((c for c in chapters(markdown) if c.title.startswith(prefix)), None)


def _plain(text: str) -> str:
    folded = unicodedata.normalize("NFD", text.lower())
    return "".join(ch for ch in folded if unicodedata.category(ch) != "Mn")


def search(markdown: str, query: str) -> list[Chapter]:
    """Chapitres qui contiennent tous les mots demandés (sans tenir compte des accents ni de la casse).

    Un titre qui correspond passe avant un corps de texte. Seuls les chapitres feuilles sont rendus quand
    un chapitre `###` contient la réponse, pour ne pas montrer deux fois le même texte."""
    words = [w for w in _plain(query).split() if len(w) > 1]
    if not words:
        return []
    hits = []
    for chapter in chapters(markdown):
        title, body = _plain(chapter.title), _plain(chapter.body)
        if all(w in body for w in words):
            hits.append((0 if all(w in title for w in words) else 1, -chapter.level, chapter))
    found = [h[2] for h in hits]
    hits = [h for h in hits if not any(o is not h[2] and o.level > h[2].level and o.body in h[2].body
                                       for o in found)]       # le sous-chapitre suffit au chapitre
    hits.sort(key=lambda h: (h[0], h[1]))
    return [c for _a, _b, c in hits][:MAX_RESULTS]
