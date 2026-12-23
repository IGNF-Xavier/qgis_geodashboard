"""Texte mis en forme des tuiles : les mêmes règles que la page exportée (`markdownBody` dans app.js).

Titres (#), listes (- ou 1.), **gras**, *italique*, `code`, [lien](adresse). Rien d'ici ne dépend de Qt.
"""

from __future__ import annotations

import html
import re

INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|\[[^\]]+\]\([^)\s]+\))")
HEADING = re.compile(r"^(#{1,3})\s+(.*)$")
ITEM = re.compile(r"^\s*([-*]|\d+\.)\s+(.*)$")
LINK = re.compile(r"^\[([^\]]+)\]\(([^)\s]+)\)$")


def _inline(text: str) -> str:
    out = []
    for position, part in enumerate(INLINE.split(text)):
        if not part:
            continue
        link = LINK.match(part) if position % 2 else None
        if link:
            out.append(f"<u>{html.escape(link[1])}</u>")
        elif position % 2 and part.startswith("**"):
            out.append(f"<b>{html.escape(part[2:-2])}</b>")
        elif position % 2 and part.startswith("*"):
            out.append(f"<i>{html.escape(part[1:-1])}</i>")
        elif position % 2 and part.startswith("`"):
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
        else:
            out.append(html.escape(part))
    return "".join(out)


def to_html(text: str) -> str:
    """HTML d'un texte mis en forme ; des lignes qui se suivent restent sur des lignes distinctes."""
    blocks: list[str] = []
    items: list[str] = []
    paragraph: list[str] = []
    ordered = False

    def close() -> None:
        if paragraph:
            blocks.append("<p>" + "<br>".join(paragraph) + "</p>")
            paragraph.clear()
        if items:
            tag = "ol" if ordered else "ul"
            blocks.append(f"<{tag}>" + "".join(f"<li>{i}</li>" for i in items) + f"</{tag}>")
            items.clear()

    for raw in text.splitlines():
        line = raw.rstrip()
        heading, item = HEADING.match(line), ITEM.match(line)
        if not line.strip():
            close()
        elif heading:
            close()
            level = len(heading[1]) + 1
            blocks.append(f"<h{level}>{_inline(heading[2])}</h{level}>")
        elif item:
            numbered = item[1][0].isdigit()
            if paragraph or (items and numbered != ordered):
                close()
            ordered = numbered
            items.append(_inline(item[2]))
        else:
            if items:
                close()
            paragraph.append(_inline(line))
    close()
    return "".join(blocks)


def first_line(text: str) -> str:
    """Première ligne sans les marques de mise en forme : le nom d'un texte dans les listes."""
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        line = re.sub(r"^(#{1,6}|[-*]|\d+\.)\s+", "", line)
        line = re.sub(r"\*\*([^*]+)\*\*|\*([^*]+)\*|`([^`]+)`",
                      lambda m: next(g for g in m.groups() if g), line)
        return re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", line)
    return ""


def facts(text: str) -> list[tuple[str, str]]:
    """« Libellé : valeur », une information par ligne (comme `factsBody` dans app.js)."""
    out = []
    for line in text.splitlines():
        if not line.strip():
            continue
        at = line.find(":")
        out.append((line[:at].strip(), line[at + 1:].strip()) if at > 0 else ("", line.strip()))
    return out
