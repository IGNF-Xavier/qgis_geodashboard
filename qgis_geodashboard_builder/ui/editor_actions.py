"""Ajouter, choisir, dupliquer, déplacer et supprimer les éléments de l'éditeur.

Mêlé à `WizardDialog`. La structure (à gauche) et l'aperçu (au centre) désignent l'élément ; ses réglages
s'affichent à droite, sans boîte de dialogue.
"""

from __future__ import annotations

import copy
from dataclasses import replace

from qgis.PyQt.QtWidgets import QLabel, QLineEdit, QMenu, QVBoxLayout, QWidget

from ..core import wizard
from ..core.charts import FLOWS, MAX_CHARTS, row_label
from ..core.forms import PIE_MAX, display_for, flow_fields, is_year_column, is_years
from ..core.i18n import colon, tr
from ..core.layout import PLACEABLE
from ..core.model import Indicator, Role
from ..core.seq import zip_strict
from ..core.templates import MAX_CARDS
from ..core.totals import chart_mix, is_total_label, total_fields, total_rows
from ..core.units import earlier_field
from .layout_canvas import DecorCommand
from .structure_panel import ROOT

# pages du panneau de droite
MAP_PANEL, CARD_PANEL, CHART_PANEL, DASHBOARD_PANEL, ELEMENT_PANEL = 2, 3, 4, 5, 7
KIND_NAMES = {"map": tr("Carte"), "indicator": tr("Chiffre"), "chart": tr("Graphique"), "table": tr(
                                        "Tableau"),
              "filter": tr("Filtre"), "text": tr("Texte"), "image": tr("Image"), "group": tr("Groupe"),
                  "sources": tr("Sources"),
              "legend": tr("Légende")}
FIXED = ("legend", "sources", "table", wizard.ABOUT_TEXT, wizard.ABOUT_FACTS)    # reconstruits à chaque fois
TECHNICAL = ("fid", "id", "gid", "ogc_fid", "objectid")
SEXES = (("h", "f"), ("hommes", "femmes"), ("homme", "femme"), ("male", "female"), ("males", "females"),
         ("men", "women"), ("m", "f"), ("masculin", "feminin"))


def sex_pair(names: list[str]) -> tuple[str, str] | None:
    """Deux champs qui se répondent (hommes / femmes) : H et F, POP_H et POP_F, Male et Female."""
    keys: dict[tuple[str, str], str] = {}
    for name in names:
        low = name.lower().replace("é", "e").replace(" ", "_")
        stem, _, last = low.rpartition("_")
        keys.setdefault((stem, last), name)
    for (stem, last), name in keys.items():
        for left, right in SEXES:
            if last == left and (stem, right) in keys:
                return name, keys[(stem, right)]
    return None


def chart_ids(count: int) -> list[str]:
    return ["chart" if n == 1 else f"chart-{n}" for n in range(1, count + 1)]


def card_ids(count: int) -> list[str]:
    return [f"indicator-{n}" for n in range(1, count + 1)]


class EditorActions:
    choosing = False                               # vrai pendant qu'une entrée de la structure s'ouvre
    element_loose: str | None = None               # élément hors des onglets choisi

    # ---- panneau de l'élément
    def _page_element(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.tab_row = QWidget()
        box = QVBoxLayout(self.tab_row)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(QLabel(tr("Nom de l'onglet")))
        self.tab_name = QLineEdit()
        self.tab_name.setMaxLength(60)
        box.addWidget(self.tab_name)
        layout.addWidget(self.tab_row)
        self.element_note = QLabel()
        self.element_note.setWordWrap(True)
        layout.addWidget(self.element_note)
        layout.addWidget(self.layout_canvas.props)
        layout.addStretch(1)
        self.tab_name.textEdited.connect(lambda _t: self.tab_renamed())
        self.tab_row.setVisible(False)
        self.element_tab: str | None = None
        return page

    def tab_renamed(self) -> None:
        text = self.tab_name.text().strip()
        if not text or self.element_tab is None:
            return
        if self.element_tab == wizard.ABOUT_PAGE:
            self.about_title_edit.setText(text)
        self.layout_canvas.rename_tab(text, self.element_tab)

    def show_tab_settings(self, pid: str) -> None:
        canvas = self.layout_canvas
        page = canvas.page(pid)
        if page is None:
            return
        self.element_tab = pid
        self.tab_row.setVisible(True)
        if self.tab_name.text() != page.title:
            self.tab_name.setText(page.title)
        self.element_note.setText(tr("Onglet du dashboard. « ＋ Ajouter » y place un nouvel élément."))
        canvas.props.setVisible(False)
        self.show_panel(ELEMENT_PANEL)

    # ---- sélection
    def tile_selected(self) -> None:
        """L'élément choisi dans l'aperçu ou la structure affiche SES réglages à droite."""
        if self.refreshing or self.pages.currentIndex() not in self.canvas_sections:
            return
        canvas = self.layout_canvas
        tiles = canvas.selected_tiles()
        self.element_tab = None
        self.tab_row.setVisible(False)
        if len(tiles) != 1:
            if tiles:
                self.element_note.setText(tr("{0} éléments choisis : déplacez-les ensemble, "
                                             "alignez-les, ou utilisez les boutons de la structure.").format(
                                              len(tiles)))
                canvas.props.setVisible(False)
                self.show_panel(ELEMENT_PANEL)
            else:
                self.show_panel(DASHBOARD_PANEL)
        else:
            self._show_settings(tiles[0].kind, tiles[0].cid)
        self.sync_structure()

    def _show_settings(self, kind: str, cid: str) -> None:
        canvas = self.layout_canvas
        if kind == "map" and cid == "map":
            self.show_panel(MAP_PANEL)
        elif kind == "indicator":
            self.fill_cards(self.card_row(cid))
            self.show_panel(CARD_PANEL)
        elif kind == "chart":
            self.fill_charts(self.chart_row(cid))
            self.show_panel(CHART_PANEL)
        elif cid in (wizard.ABOUT_TEXT, wizard.ABOUT_FACTS):
            self.show_panel(DASHBOARD_PANEL)
            (self.about_edit if cid == wizard.ABOUT_TEXT else self.about_facts_edit).setFocus()
        else:
            canvas.show_props()
            decor = canvas.decor_tile() is not None
            canvas.props.setVisible(decor)
            notes = {"table": tr("Tableau des lignes visibles : colonnes et recherche dans le dashboard."),
                     "sources": tr("Page des sources : ses mentions se saisissent à l'étape « Exporter "
                                   "».")}
            self.element_note.setText("" if decor else notes.get(kind, ""))
            self.show_panel(ELEMENT_PANEL)

    def card_row(self, cid: str) -> int:
        content = self.layout_canvas.content
        component = next((c for c in content.dashboard.components if c.id == cid), None)
        wanted = component.options.get("indicator") if component else None
        return next((k for k, card in enumerate(self.current_cards()) if card.id == wanted), 0)

    def chart_row(self, cid: str) -> int:
        order = [c.id for c in self.layout_canvas.content.dashboard.components if c.type == "chart"]
        return order.index(cid) if cid in order else 0

    def selected_cids(self) -> list[str]:
        return [t.cid for t in self.layout_canvas.selected_tiles()]

    def select_tiles(self, cids: list[str], *, quiet: bool = False) -> None:
        canvas = self.layout_canvas
        before = self.refreshing
        self.refreshing = before or quiet
        try:
            canvas.scene.clearSelection()
            for cid in cids:
                if cid in canvas.tiles:
                    canvas.tiles[cid].setSelected(True)
                    canvas.anchor = cid
                    canvas.view.ensureVisible(canvas.tiles[cid], 0, 20)
        finally:
            self.refreshing = before

    def select_for_panel(self, index: int) -> None:
        """À l'ouverture d'un panneau, l'aperçu montre l'élément qu'il règle."""
        canvas = self.layout_canvas
        if canvas.content is None:
            return
        cid = None
        if index == MAP_PANEL:
            cid = "map"
        elif index == CARD_PANEL:
            cards = self.current_cards()
            row = self.card_list.currentRow()
            if 0 <= row < len(cards):
                cid = next((c.id for c in canvas.content.dashboard.components if c.type == "indicator"
                            and c.options.get("indicator") == cards[row].id), None)
        elif index == CHART_PANEL:
            order = [c.id for c in canvas.content.dashboard.components if c.type == "chart"]
            row = self.chart_list.currentRow()
            cid = order[row] if 0 <= row < len(order) else None
        elif index == ELEMENT_PANEL:
            return
        if cid is not None and cid not in canvas.tiles:
            page = next((p for p in canvas.content.dashboard.pages if cid in p.components), None)
            if page is not None:
                self.show_tab(page.id)
        self.select_tiles([cid] if cid else [], quiet=True)
        self.sync_structure()

    def show_tab(self, pid: str) -> None:
        canvas = self.layout_canvas
        if pid != canvas.page_id and canvas.page_box.findData(pid) >= 0:
            canvas.page_box.setCurrentIndex(canvas.page_box.findData(pid))

    # ---- structure
    def sync_structure(self) -> None:
        canvas = self.layout_canvas
        if self.choosing:                          # la sélection en cours de traitement reste affichée
            return
        if canvas.content is None:
            self.structure.fill([], [], [])
            return
        dashboard = canvas.content.dashboard
        components = {c.id: c for c in dashboard.components}
        cards = {c.id: c for c in dashboard.components}

        def label(cid: str) -> str:
            component = components[cid]
            kind = KIND_NAMES.get(component.type, component.type)
            if component.type == "text" and component.options.get("style") == "title":
                kind = tr("Titre")
            name = canvas.element_name(component)
            return f"{kind}{colon()}{name}" if name else kind

        tabs = []
        for page in dashboard.pages:
            frames = canvas.frames.get(page.id, {})
            shown = sorted((c for c in frames if c in cards), key=lambda c: (frames[c].y, frames[c].x))
            tabs.append((page.id, page.title, [(cid, label(cid)) for cid in shown]))
        loose = [(c.id, label(c.id)) for c in canvas.unplaced()]
        selected = [("tile", canvas.page_id, cid) for cid in self.selected_cids()]
        if not selected:
            index = self.pages.currentIndex()
            if index == ELEMENT_PANEL and self.element_tab:
                selected = [("tab", self.element_tab)]
            elif index == ELEMENT_PANEL and self.element_loose:
                selected = [("loose", self.element_loose)]
            elif index == DASHBOARD_PANEL:
                selected = [ROOT]
        self.structure.fill(tabs, loose, selected)
        self.structure.add_actions["map"].setEnabled(True)
        self.fill_field_list()

    def structure_chosen(self, key: tuple) -> None:
        keys = self.structure.keys()
        self.choosing = True
        try:
            self._choose(key, keys)
        finally:
            self.choosing = False
        self.sync_structure()

    def _choose(self, key: tuple, keys: list[tuple]) -> None:
        canvas = self.layout_canvas
        if self.pages.currentIndex() not in self.canvas_sections:
            self.go(DASHBOARD_PANEL)
        self.element_loose = key[1] if key[0] == "loose" else None
        if key == ROOT:
            self.element_tab = None
            self.select_tiles([], quiet=True)
            self.show_panel(DASHBOARD_PANEL)
        elif key[0] == "tab":
            self.select_tiles([], quiet=True)
            self.show_tab(key[1])
            self.show_tab_settings(key[1])
        elif key[0] == "tile":
            self.show_tab(key[1])
            self.select_tiles([k[2] for k in keys if k[0] == "tile" and k[1] == key[1]] or [key[2]])
        else:                                                    # hors des onglets
            self.select_tiles([], quiet=True)
            self.tab_row.setVisible(False)
            self.element_tab = None
            self.element_note.setText(tr("Élément placé dans aucun onglet : « Déplacer vers un onglet » "
                                         "le remet dans le dashboard."))
            canvas.props.setVisible(False)
            self.show_panel(ELEMENT_PANEL)

    # ---- ajouter
    def add_element(self, kind: str) -> str | None:
        """Ajoute dans l'onglet affiché, avec des choix par défaut réglables à droite."""
        if self.table is None:
            return None
        if kind == "data":
            self.go(0)
            return None
        if self.pages.currentIndex() not in self.canvas_sections:
            self.go(DASHBOARD_PANEL)
        else:
            self.refresh_if_changed()
        canvas = self.layout_canvas
        if kind == "map" and self.no_map():
            self.go(MAP_PANEL)
            self.status_label.setText(tr("Choisissez une représentation pour ajouter la carte."))
            return None
        if canvas.content is None:
            self.status_label.setText(self.map_problem())
            return None
        if kind == "tab":
            pid = canvas.add_tab()
            if pid:
                self.select_tiles([], quiet=True)
                self.show_tab_settings(pid)
                self.sync_structure()
                self.tab_name.setFocus()
                self.tab_name.selectAll()
            return pid
        page = canvas.page_id
        if kind == "card":
            count = len(self.current_cards())
            self.add_card()
            return self._place_new(card_ids(len(self.current_cards()))[count:], page)
        if kind == "catalogue":
            count = len(self.current_cards())
            self.open_catalogue()
            return self._place_new(card_ids(len(self.current_cards()))[count:], page)
        if kind == "chart":
            count = len(self.charts)
            self.add_chart()
            return self._place_new(chart_ids(len(self.charts))[count:], page)
        options = {"title": {"style": "title"}, "text": {"style": "text"}}.get(kind)
        cid = canvas.add_decor("text" if kind in ("title", "text") else kind, options)
        if cid is None:
            self.status_label.setText(canvas.status.text())
        else:
            self.select_tiles([cid])
            self.tile_selected()
        return cid

    def _place_new(self, cids: list[str], page: str) -> str | None:
        """Les nouveaux chiffres et graphiques vont dans l'onglet choisi, puis sont sélectionnés."""
        if not cids:
            return None
        self.refresh_layout()
        canvas = self.layout_canvas
        if canvas.content is None or canvas.page(page) is None:
            return None
        moving = [c for c in cids if c not in canvas.page(page).components]
        if moving:
            canvas.move_elements(moving, page)
        self.show_tab(page)
        self.select_tiles([cids[-1]])
        self.tile_selected()
        return cids[-1]

    # ---- un champ posé sur l'aperçu
    def fill_field_list(self) -> None:
        found = self.field_suggestions(None) if self.table is not None else {}
        labels = self.effective_labels()
        names = [*found.get("numbers", []), *found.get("categories", [])]
        self.field_list.fill([(n, labels.get(n, n)) for n in dict.fromkeys(names)])

    def field_choices(self, name: str) -> list[tuple[str, str, object]]:
        """(libellé, sorte, contenu) de ce qu'on peut faire d'un champ."""
        found = self.field_suggestions(None)
        labels = self.effective_labels()
        label = labels.get(name, name)
        series = [{"label": label, "field": name}]
        choices: list[tuple[str, str, object]] = []
        if name in found.get("numbers", []):
            rate = self.roles.get(name) is Role.RATE
            title = tr("Chiffre : moyenne") if rate else tr("Chiffre : total")
            choices.append((title, "card", "mean" if rate else "sum"))
            entity = next((n for n in found["names"] if n in found["categories"]), None)
            if entity:
                title = tr("Graphique : une barre par {0}").format(labels.get(entity, entity))
                choices.append((title, "chart", {"kind": "grouped", "category": entity, "series": series}))
            group = next((c for c in found["categories"] if c != entity and c not in found["years"]), None)
            if group and not rate:                          # additionner des taux n'aurait pas de sens
                choices.append((tr("Graphique : total par {0}").format(labels.get(group, group)), "chart",
                                {"kind": "grouped", "category": group, "series": series}))
            choices.append((tr("Graphique : répartition des valeurs"), "chart",
                            {"kind": "histogram", "x": name}))
        elif self.roles.get(name) is Role.UNKNOWN:           # un comptage sur un rôle douteux trompe
            choices.append((tr("Confirmer le rôle de « {0} » (section Champs)…").format(label), "role", None))
        elif name in found.get("categories", []):
            count = next((c for c in self.current_cards() if c.type == "count" and not c.dataset), None)
            if count and name not in found["names"]:         # « nombre par nom » vaudrait toujours 1
                choices.append((tr("Graphique : nombre par {0}").format(label), "chart",
                                {"kind": "bar", "category": name, "indicator": count.id}))
            choices.append((tr("Filtre : {0}").format(label), "filter", None))
        return choices

    def field_menu(self, name: str, where, cell: tuple[int, int] | None = None) -> None:
        menu = QMenu(self)
        for title, kind, content in self.field_choices(name):
            action = menu.addAction(title)
            action.triggered.connect(lambda _checked=False, k=kind, c=content: self.add_from_field(
                name, k, c, cell))
        if not menu.isEmpty():
            menu.exec(where)

    def field_dropped(self, name: str, column: int, row: int, where) -> None:
        self.field_menu(name, where, (column, row))

    def add_from_field(self, name: str, kind: str, content,
                       cell: tuple[int, int] | None = None) -> str | None:
        """Crée l'élément, le met dans l'onglet affiché, à l'endroit du dépôt s'il y en a un."""
        canvas = self.layout_canvas
        if canvas.content is None or self.table is None:
            return None
        page = canvas.page_id
        if kind == "role":
            self.go(1)
            return None
        if kind == "card":
            cards = list(self.current_cards())
            if len(cards) >= MAX_CARDS:
                self.status_label.setText(tr("Au plus {0} cartes.").format(MAX_CARDS))
                return None
            number = next(n for n in range(1, 100) if f"card-{n}" not in {c.id for c in cards})
            label = self.effective_labels().get(name, name)
            title = tr("{0} (moyenne)") if content == "mean" else tr("{0} (total)")
            cards.append(Indicator(f"card-{number}", title.format(label), content, field=name,
                                   previous=earlier_field(name, self.field_suggestions(None)["numbers"])))
            self.cards = cards
            self.fill_cards(len(cards) - 1)
            self.update_buttons()
            cid = self._place_new(card_ids(len(cards))[len(cards) - 1:], page)
        elif kind == "chart":
            count = len(self.charts)
            if count >= MAX_CHARTS:
                return None
            self.charts.append(copy.deepcopy(content))
            self.fill_charts(count)
            self.update_buttons()
            cid = self._place_new(chart_ids(len(self.charts))[count:], page)
        else:
            cid = canvas.add_decor("filter", {"fields": [name]})
            if cid:
                self.select_tiles([cid])
                self.tile_selected()
        if cid and cell:
            canvas.place_at(cid, *cell)
        return cid

    # ---- dupliquer, supprimer, déplacer
    def structure_action(self, action: str) -> None:
        keys = self.structure.keys()
        if not keys:
            keys = [("tile", self.layout_canvas.page_id, c) for c in self.selected_cids()]
        if not keys or self.layout_canvas.content is None:
            return
        key = keys[0]
        if key[0] == "tab":
            self.show_tab(key[1])
            if action == "duplicate":
                pid = self.layout_canvas.duplicate_tab()
                if pid:
                    self.show_tab_settings(pid)
            elif action == "delete":
                self.layout_canvas.remove_tab()           # ses éléments restent, hors des onglets
                self.show_panel(DASHBOARD_PANEL)
            elif action in ("up", "down"):
                self.layout_canvas.move_tab(-1 if action == "up" else 1)
                self.show_tab_settings(key[1])
            self.sync_structure()
        elif action == "duplicate":
            self.duplicate_element(key[-1])
        elif action == "delete":
            self.delete_elements([k[-1] for k in keys if k[0] in ("tile", "loose")])

    def move_selection(self, target: str) -> None:
        cids = [k[-1] for k in self.structure.keys() if k[0] in ("tile", "loose")]
        canvas = self.layout_canvas
        if not cids or canvas.content is None:
            return
        canvas.move_elements(cids, target or None)
        if target:
            self.show_tab(target)
            self.select_tiles(cids)
        else:
            self.show_panel(DASHBOARD_PANEL)
        self.sync_structure()

    def duplicate_element(self, cid: str) -> str | None:
        canvas = self.layout_canvas
        component = canvas.component(cid)
        page = canvas.page_id
        if component.type == "indicator":
            cards = list(self.current_cards())
            if len(cards) >= MAX_CARDS:
                self.status_label.setText(tr("Au plus {0} cartes.").format(MAX_CARDS))
                return None
            card = cards[self.card_row(cid)]
            number = next(n for n in range(1, 100) if f"card-{n}" not in {c.id for c in cards})
            cards.append(replace(card, id=f"card-{number}", label=tr("{0} (copie)").format(
                                                                      card.label)))
            self.cards = cards
            self.fill_cards(len(cards) - 1)
            return self._place_new(card_ids(len(cards))[-1:], page)
        if component.type == "chart":
            count = len(self.charts)
            options = copy.deepcopy(self.charts[self.chart_row(cid)])
            if options.get("title"):
                options["title"] += " (copie)"
            self.charts.append(options)
            self.fill_charts(len(self.charts) - 1)
            return self._place_new(chart_ids(len(self.charts))[count:], page)
        if cid in ("legend", "sources", wizard.ABOUT_TEXT, wizard.ABOUT_FACTS):
            self.status_label.setText(tr("Cet élément n'existe qu'en un exemplaire."))
            return None
        options = None if cid == "map" else copy.deepcopy(component.options)
        if options is not None:
            options.pop("field" if component.type in ("filter", "table") else "", None)
        new = canvas.add_decor(component.type, options)
        if new:
            self.select_tiles([new])
            self.tile_selected()
        return new

    def delete_elements(self, cids: list[str]) -> None:
        """Chiffres et graphiques sont supprimés ; les autres tuiles aussi (annulable) ; la légende, les
        sources, le tableau principal et les textes d'accueil sont seulement retirés de l'onglet."""
        canvas = self.layout_canvas
        if canvas.content is None or not cids:
            return
        components = {c.id: c for c in canvas.content.dashboard.components}
        cids = [c for c in cids if c in components]
        cards = list(self.current_cards())
        gone_cards = {self.card_row(c) for c in cids if components[c].type == "indicator"}
        gone_charts = {self.chart_row(c) for c in cids if components[c].type == "chart"}
        for cid in cids:
            component = components[cid]
            if component.type in ("indicator", "chart"):
                continue
            if cid == "map":
                self.template_box.setCurrentIndex(self.template_box.findData(wizard.NO_MAP))
            elif cid in FIXED:
                if component.type in PLACEABLE:
                    canvas.move_elements([cid], None)
            elif canvas.page(canvas.page_id) and cid in canvas.tiles:
                canvas.undo_stack.push(DecorCommand(canvas, canvas.page_id, component,
                                                    canvas.tiles[cid].frame, False))
            else:                                             # hors des onglets : rien à annuler
                canvas.content.dashboard.components.remove(component)
                canvas.changed.emit()
        if gone_cards:
            kept = [k for k in range(len(cards)) if k not in gone_cards]
            self._renumber(card_ids(len(cards)), kept, card_ids(len(kept)))
            self.cards = [cards[k] for k in kept]
            self.fill_cards(0)
        if gone_charts:
            kept = [k for k in range(len(self.charts)) if k not in gone_charts]
            self._renumber(chart_ids(len(self.charts)), kept, chart_ids(len(kept)))
            self.charts = [self.charts[k] for k in kept]
            self.fill_charts(0)
        self.update_buttons()
        self.refresh_if_changed()
        self.select_tiles([], quiet=True)
        self.show_panel(DASHBOARD_PANEL)
        self.sync_structure()

    def _renumber(self, before: list[str], kept: list[int], after: list[str]) -> None:
        """Les identifiants suivent l'ordre des listes : onglets, cadres et filtres suivent."""
        names: dict[str, str | None] = dict.fromkeys(before)
        names.update({before[k]: after[n] for n, k in enumerate(kept)})

        def mapped(cids):
            return [names.get(c, c) for c in cids if names.get(c, c) is not None]

        if self.tabs:
            self.tabs = [dict(t, components=mapped(t["components"])) for t in self.tabs]
        self.layout_frames = {pid: {names.get(c, c): f for c, f in frames.items() if names.get(c, c)}
                              for pid, frames in self.layout_frames.items()}
        self.unplaced = set(mapped(self.unplaced))
        for item in self.decor:
            if item["options"].get("targets"):
                item["options"]["targets"] = mapped(item["options"]["targets"])

    # ---- totaux et sous-totaux : signalés, l'utilisateur décide
    def totals_of(self, dataset: str | None) -> dict[str, list[str]]:
        """Champs égaux à la somme d'autres champs (calculé une fois par lecture)."""
        cache = getattr(self, "totals_cache", None)
        if cache is None:
            cache = self.totals_cache = {}
        if dataset not in cache:
            table, roles, columns = self.data_of(dataset)
            numeric = [] if table is None else wizard.numeric_fields(table, roles)
            cache[dataset] = total_fields(columns or {}, numeric)
        return cache[dataset]

    def total_note(self, name: str) -> list[str]:
        parts = self.totals_of(None).get(name)
        if not parts:
            return []
        shown = ", ".join(parts[:3]) + ("…" if len(parts) > 3 else "")
        return [tr("Total de {0} : ne pas le mêler à ses composantes dans un graphique.").format(
                    shown)]

    def show_chart_totals(self) -> None:
        row = self.chart_list.currentRow()
        options = self.charts[row] if 0 <= row < len(self.charts) and self.table is not None else {}
        dataset = options.get("dataset")
        columns = self.data_of(dataset)[2] if options else {}
        labels = {} if dataset else self.effective_labels()
        mixed = chart_mix(options, self.totals_of(dataset), labels) if options else []
        lines = total_rows(columns or {}, options.get("category"))
        self.chart_skip_totals.setVisible(bool(lines) or bool(options.get("skipTotals")))
        notes = []
        if mixed:
            names = ", ".join(f"« {labels.get(n, n)} »" for n in mixed)
            notes.append(tr("<b>Total mélangé à ses composantes</b> : {0}.").format(names))
        if lines and not options.get("skipTotals"):
            notes.append(tr("<b>Lignes de total parmi les catégories</b> : {0}.").format(
                             ', '.join(lines[:3])))
        self.chart_total_note.setText("<br>".join(notes))
        self.chart_total_note.setVisible(bool(notes))
        self.chart_drop_total.setVisible(bool(mixed))

    def drop_chart_totals(self) -> None:
        row = self.chart_list.currentRow()
        if not 0 <= row < len(self.charts):
            return
        options = self.charts[row]
        dataset = options.get("dataset")
        mixed = chart_mix(options, self.totals_of(dataset), {} if dataset else self.effective_labels())
        kept = [s for s in options.get("series", []) if s.get("field") not in mixed]
        if kept:
            self.charts[row] = dict(options, series=kept)
            self.fill_charts(row)
            self.update_buttons()

    # ---- choix par défaut
    def field_suggestions(self, dataset: str | None) -> dict[str, list[str]]:
        """Champs utiles d'une source, jamais un identifiant ni un code : nombres, catégories (les vraies
        catégories avant les noms d'entités), noms."""
        table, roles, _columns = self.data_of(dataset)
        if table is None:
            return {}

        def usable(name: str) -> bool:
            return name.lower() not in TECHNICAL and roles.get(name) not in (Role.IDENTIFIER, Role.CODE)

        # une colonne d'années reste une catégorie, même prise pour un identifiant faute de doublons
        allowed = wizard.chart_categories(table, roles)
        years = [n for n in allowed if is_year_column(n, _columns.get(n, []))]
        categories = [n for n in allowed if usable(n) or n in years]
        return {"numbers": [n for n in wizard.numeric_fields(table, roles) if usable(n) and n not in years],
                "categories": sorted(categories,
                                     key=lambda n: (n in years, roles.get(n) is not Role.NOMINAL)),
                "years": years,
                "names": [c.name for c in table.columns if roles.get(c.name) is Role.NAME]}

    def default_card(self, cards: list[Indicator], identifier: str) -> Indicator:
        """Le prochain champ numérique qui n'a pas encore de chiffre ; sinon le nombre d'entités."""
        used = {c.field for c in cards} | {c.numerator for c in cards}
        numbers = self.field_suggestions(None)["numbers"]
        name = next((n for n in numbers if n not in used), None)
        if name is None:
            return Indicator(identifier, tr("Entités"), "count")
        rate = self.roles.get(name) is Role.RATE
        label = self.effective_labels().get(name, name)
        return Indicator(identifier, f"{label} ({'moyenne' if rate else 'total'})",
                         "mean" if rate else "sum", field=name)

    def proposed_display(self, columns: dict, category: str, name: str) -> str:
        """Courbe pour des années, camembert pour les parts d'un tout (une ligne par catégorie)."""
        keys = [row_label(v) for v in columns.get(category, [])]
        if len(set(keys)) == len(keys):
            rows = [(k, v) for k, v in zip_strict(keys, columns.get(name, [])) if not is_total_label(k)]
            totals = [v for k, v in zip_strict(keys, columns.get(name, [])) if is_total_label(k) and v]
            percent = self.roles.get(name) is Role.RATE
            return display_for([k for k, _v in rows], [v for _k, v in rows], percent, totals)
        return "line" if is_years(list(dict.fromkeys(keys))) else "bars"

    def proposed_flow(self) -> dict | None:
        """Un diagramme de Sankey pour la première table d'origines et de destinations qui n'en a pas."""
        drawn = {c.get("dataset") for c in self.charts if c.get("kind") in FLOWS}
        for dataset, _name in self.datasets():
            found = self.field_suggestions(dataset)
            ends = flow_fields([*found.get("categories", []), *found.get("names", [])])
            if dataset not in drawn and ends and found["numbers"]:
                chart = {"kind": "sankey", "origin": ends[0], "destination": ends[1],
                         "value": found["numbers"][0]}
                return {**chart, "dataset": dataset} if dataset else chart
        return None

    def proposed_trend(self) -> dict | None:
        """Une courbe pour la première table d'années qui n'en a pas."""
        drawn = {c.get("dataset") for c in self.charts if c.get("display") == "line"}
        for dataset, _name in self.datasets():
            found = self.field_suggestions(dataset)
            if dataset in drawn or not found.get("years") or not found["numbers"]:
                continue
            name = found["numbers"][0]
            label = self.effective_labels().get(name, name) if dataset is None else name
            chart = {"kind": "grouped", "display": "line", "category": found["years"][0],
                     "series": [{"label": label, "field": name}]}
            return {**chart, "dataset": dataset} if dataset else chart
        return None

    def default_chart(self) -> dict:
        """Un graphique différent de ceux déjà là, dans la forme qui convient aux données : flux entre une
        origine et une destination, pyramide hommes / femmes, parts d'un total, évolution par années,
        sinon un champ par catégorie."""
        found = self.field_suggestions(None)
        categories, numbers = found["categories"], found["numbers"]
        labels = self.effective_labels()
        totals = self.totals_of(None)
        numbers = [n for n in numbers if n not in totals and not is_total_label(labels.get(n, n))] or numbers
        columns = self.data_of(None)[2]
        skip = {"skipTotals": True} if categories and total_rows(columns, categories[0]) else {}
        flows = self.proposed_flow()
        if flows:
            return flows
        pair = sex_pair(numbers)
        if categories and pair and not any(c.get("kind") == "pyramid" for c in self.charts):
            return {"kind": "pyramid", "category": categories[0], "left": pair[0], "right": pair[1],
                    "leftLabel": tr("Hommes"), "rightLabel": tr("Femmes"), **skip}
        trend = self.proposed_trend()
        if trend:
            return trend
        used = {s.get("field") for c in self.charts for s in c.get("series") or []}
        if not any(c.get("kind") == "fields" and c.get("display") == "pie" for c in self.charts):
            for parts in totals.values():                    # les composantes d'un total : des parts
                if 2 <= len(parts) <= PIE_MAX and not set(parts) & used:
                    return {"kind": "fields", "display": "pie",
                            "series": [{"label": labels.get(n, n), "field": n} for n in parts]}
        name = next((n for n in numbers if n not in used), numbers[0] if numbers else None)
        if categories and name:
            chart = {"kind": "grouped", "category": categories[0],
                     "series": [{"label": labels.get(name, name), "field": name}], **skip}
            display = self.proposed_display(columns, categories[0], name)
            return chart if display == "bars" else {**chart, "display": display}
        if numbers:
            return {"kind": "fields",
                    "series": [{"label": labels.get(n, n), "field": n} for n in numbers[:4]]}
        return {"kind": "bar", "category": categories[0] if categories else "", "indicator": "n"}
