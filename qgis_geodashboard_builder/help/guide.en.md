# User guide

Version 1.1.3, experimental. This guide describes what the extension does today, including its
limits. It has not been reviewed by anyone outside the project.

**Built-in help.** This guide is also in the editor: the “Help” button (or the F1 key) opens a panel on
the right, showing the chapter for the current section. The table of contents changes chapter, and the
search box finds a word in the whole guide. The panel stays open or closed from one session to the next.

## What the extension is for

From **one layer** of polygons or points in your QGIS project, it produces a **folder** that you open by
double-clicking in a browser: a map, indicators, a filter, a chart and a table. The folder works offline
and needs neither QGIS nor the internet. There is no basemap.

Not supported: lines, rasters, PDF export (use “Print”) and built-in online publishing. Only one layer
carries the map; other tables can go with it, through a join.

## Installation

1. Download the ZIP of the latest version from the project's
   [releases](https://github.com/IGNF-Xavier/qgis_geodashboard/releases) page (or build it with
   `python tools/package.py`).
2. In QGIS: Plugins menu, Manage and Install Plugins, “Install from ZIP” tab, choose the file.
3. A single “GeoDashboard Builder” entry appears in the Plugins menu and the toolbar: it opens the window,
   where every path starts.

Target versions: QGIS 3.44 LTR and QGIS 4.4. If the extension does not appear, check in the plugin manager
settings that experimental plugins are shown.

**Language.** The interface, this help and the exported dashboards are in French when QGIS is in French,
and in English otherwise. The “Language” list of the home page forces one or the other; the change
applies the next time QGIS starts. Titles already typed or saved in a project are never translated.

## Using the extension

### Home

The window opens on a home page: illustrated cards to create a dashboard or try one, then “Resume” and
“Profiles”.

- **Create a dashboard**: “From a layer”; “From statistical layers” (tables that a profile recognises);
  “Try: fictional municipalities” and “Try: fictional statistics”, which load invented data and open a
  dashboard ready to be changed.
- **Resume**: “Open” the dashboard saved in the project, “Export again” over the previous export, or “Open a
  work folder…”.
- **Profiles**: “Manage profiles…”.

**Closing the editor.** If some settings are not saved, the editor asks before closing: save in the project,
discard or cancel. “Resume” applies only to the layer of the dashboard; if its file was moved, renamed or
deleted, the home page says so: restore the source in QGIS. A dashboard written by a later version may carry
settings unknown to this one: they are named when resumed and lost at the next save.

### The working screen

The window can be enlarged (“Enlarge” button or its edges): the preview takes the extra room, which makes
placing the tiles easier. Its size is restored the next time.

The dashboard is proposed as soon as the data are read; you then adjust it, in any order. Each area of the
window has one role:

- On the left, the **steps** (Data, Fields and cleaning, Compose the dashboard, Export) and, while
  composing, the **structure** of the dashboard: the tabs then their elements. This is the only place
  where you **add** (“＋ Add”, “＋ Tab”), **duplicate**, **delete** and **move**, the same way for every
  kind of element (buttons under the structure, or right click; Delete key in the preview).
  Below it, the **fields to drag** onto the preview.
- In the centre, the **preview** of the chosen tab, on the whole width. It is used to choose an element and
  to arrange the tiles.
- On the right, the **settings of the chosen element**, and of it alone. With no element chosen (or with
  “Dashboard settings”), the settings of the whole dashboard.
- At the top, the **Project** bar: title, profile (Save, Save as…, Manage…), “Preview” (in the browser),
  “Export…”, “Help”, “Home”.

Choices are kept from one section to another; if a change makes a choice impossible, a note explains it.
The browser preview exports to a temporary folder, deleted when the window closes.

### Working in QGIS meanwhile

The editor is a window of its own: it does not block QGIS. You can minimise it, put it behind, filter or
correct your layers; the extension icon brings it back. It follows the project:

- a layer **added** shows up in its lists, without touching your settings;
- a read layer **modified** (edits, layer filter, reload) shows a banner with "Read the data again": the
  preview keeps the old values until you do, the export always reads the layers again. When reading again,
  roles and choices stay, even if the filter leaves a single value;
- a layer **removed** takes with it what relied on it, and the editor says so;
- before the **project is closed or replaced**, or **QGIS is quit**, it asks what to do with unsaved work.
  When the project closes, this is the last chance to make a working folder of it: the question comes back
  until the work is saved or discarded, and a related table already removed from the project does not
  prevent saving (its data is not copied into the folder).

### Profiles

A **profile** keeps what is reused: the presentation of a dashboard (roles, cleaning, map, filters,
figures, charts, tabs), and for statistical tables the reading rules, the curation and the translations.
You can have as many as you like.

- In the top bar, choosing a profile applies its presentation to the data read; whatever relies on a missing
  field is removed and listed (“not restored” or “partly restored”).
- “Save” updates the chosen profile, “Save as…” creates one. An existing profile is only replaced after
  confirmation.
- “Manage…” lists the profiles: import (files or ZIP), export to share, duplicate, delete, create reading
  rules, copy an example, set a folder shared by a team.

**Reopening a dashboard already made.** “Save the work folder…” (Export step) writes into an empty folder
the **complete data** (GeoPackage), the QGIS style of the layers, the images and the configuration. Later,
even in an empty project, “Open a work folder…” (home page): choose the `travail.json` file of that folder.
This folder also holds the fields that are not released: **do not publish it** (the folder to publish is
the export one).

The window has four **steps** (Data, Fields and cleaning, Compose the dashboard, Export). Chapters 3 to 6
below describe the settings shown on the right while composing: map, figure, chart, whole dashboard.

### 1. Data

Choose the layer. The extension reports the number of features and fields, the coordinate reference system
and the blocking problems (invalid layer, no geometry, lines, empty). “Read the data” loads the values in
the background (60 fields at most). Your layer is never modified.

#### Describing your data (optional)

If your data are already described, the plugin takes the description instead of guessing. Three sources
are possible, together or separately:

- **the QGIS project**, with nothing to do: field aliases and comments, value lists, database domains,
  project relations and joins, relations written in a GeoPackage, a geodatabase or PostgreSQL;
- **a file**, through “Add a description…”: **SDMX** structure (ISO 17369, SDMX-ML 2.1 or 3.0), **ISO 19110**
  feature catalogue (XML), or **Data Package** (`datapackage.json` or Table Schema).

What is taken from it: field labels, units, labels in place of codes (untick to keep the codes), “no
information” values, fields not to be added up, home page text, **linked tables** (“Add linked tables”) and
the links proposed by the levels assistant. What you set by hand always wins. If two sources contradict
each other, the order of priority is: SDMX, ISO 19110, QGIS project, Data Package.

A table is recognised by its name (that of the layer or of the file), otherwise by its fields.

What these formats do not say:

- **ISO 19110** declares associations and their cardinalities, but not the fields that carry them: the plugin
  keeps the only field with the same name on both sides, to be checked.
- **SDMX** only describes the structure: the data (CSV whose columns are the SDMX identifiers) are loaded in
  QGIS. A total code (`_T`) is reported, so as not to count twice.
- Only the **Data Package** has a place for units and the additive nature, through two properties specific to
  the plugin: `"unit": "%"` and `"additive": false`.
- None can say that a column label is stored in another column (`categorie_1`, `valeur_1`,
  `categorie_2`…): that case belongs to “Statistical layers described by a profile”, further down.

#### Geographic levels (nested filter)

To go from the country to the municipality (or follow any other nesting): read the finest layer, then open
**Geographic levels assistant…**, in four screens.

1. **The layers**: tick one layer per higher level and order them from the largest to the smallest. The
   “second path” is for a subdivision that does not nest (groupings of municipalities).
2. **The links**: for each level, code field, name field and the field that designates the parent. They are
   proposed from their values, with the number of units found. If the level layer has no parent field, the
   code can be read in the layer read (choice “… (from the layer read)”: a table of municipalities that
   also carries the region code is enough to link the departments). Otherwise choose “(from the geometry)”:
   the parent is the outline that contains the unit.
3. **The values not to be added up**: medians, rates, indices. Counts stay unticked.
4. **Check**: duplicate, empty or unknown codes, and an example of drilling down. “Apply” fills the table
   under the button, which can also be edited by hand (“Check the codes”).

In the dashboard, one list per level sits at the top of the page: each only offers what belongs to the
choice made above. These lists only appear in the tabs where the territory changes something: a tab that
only shows national tables without a join has none. A click on the map goes down one level; zooming does
not change level. Figures, charts, tables and filters follow the territory, as do the maps to compare: at
the same level as the main map, with their own values. Map: choropleth, categories or proportional circles.
The preview in QGIS shows the finest level. Data format and example: page “Niveaux géographiques” of the
documentation (`docs/hierarchie-territoriale.md`, in French).

### 2. Fields and cleaning

Each field gets a proposed **role**, with the reason: identifier, code, name, category, count, rate,
measure, date or “ignore”. Uncertain proposals are marked “to confirm”. Units are never guessed. The
proposal reads the field name and its QGIS alias, with French, English, Spanish, Portuguese and German
words.

An empty text, or one made of spaces only, counts as a missing value, like NULL: a single “(vide)”
(empty) line in filters and charts. A field with no value at all gives no filter.

Tick “Confirmed” when the role suits you; changing the role ticks the box. A field to confirm cannot be
mapped until it is confirmed: the preview stays whole, but the map waits for the confirmation and says so.

Identifiers, codes, names and dates are never proposed as a map variable.

**Dashboard label.** For each field the table shows its **existing alias** (the one the QGIS layer gives it,
empty if none) and a **Dashboard label** column that you fill in (double click), for instance to translate a
name. Without input, the adapter label then the layer alias are used; typing the field name again goes back
to the name. The label replaces the field name in the editor, the map title and legend, the proposed
indicator cards, the charts created afterwards, the filters and the table headers (CSV included). It is
saved with the dashboard and found again when resuming. Cards and charts already changed by hand keep their
title.

**Unit and year.** The “Unit” and “Year” columns are empty: nothing is guessed. What you type there (double
click) is shown with the figures (unit after the value, year in the title), the map title, the automatic
chart titles (when all the fields shown have the same unit or the same year) and the table headers. A figure
can have its own unit and year, typed in its settings. A title that already contains them is not repeated.

**Totals and subtotals.** A field equal to the sum of other fields is reported under “Warnings”. In a
chart's settings, a total shown with its components is reported, with “Remove the total from the series”;
when the category field has “Total”, “Sous-total” or “Ensemble” rows, the box “Leave out the “Total” rows”
removes them from the chart. An added chart avoids totals and leaves those rows out by itself; charts
already made are not changed. Detection by name or by values can be wrong: you keep control.

**Layer with 1 or 2 features.** A layer of countries or national totals has only one or two areas: a map has
nothing to compare. The extension says so as soon as the layer is chosen, and all possible representations
become “discouraged” for that reason. You can still export (indicators, table and card remain useful). With a
single feature, representations based on a value stay “impossible”: a single value is constant.

**Proposed cleaning.** Above the table, the extension reports:

- **missing value codes** (for instance `-999999`, or any value made of 9s outside the range of the other
  values): ticked by default if the code is negative or has at least five digits, otherwise left unticked.
  The values concerned become “no data” everywhere: classes, totals, chart, table and exported files;
- **text fields containing only numbers** (`'1352.0'`, `12,5`, `1 352`): converted to numbers. Codes with
  leading zeros (`007`) and ambiguous forms (`1,234`) stay as text.

- **“no information” texts**: `noInformation`, `No Information`, `Not Applicable`, `n/a`. The comparison
  ignores case, spaces, hyphens and underscores (the first two spellings make a single choice); `NA`, often a
  country code, is never touched. These texts become “no data” instead of appearing as a category.

- **camelCase labels** (`manufacturingProcessing`): shown as “Manufacturing processing” in the legend,
  filters, chart and table. Only fields made solely of identifiers with a lowercase initial (single words
  such as `intact` are allowed), with at least one real camelCase value and at most 50 distinct values, are
  proposed: proper nouns, sentences, codes and nearly unique fields are never touched, nor those where two
  values would give the same label. The text is only reformatted, never translated: a word truncated in the
  source (`beverageManufac`) stays so.

Under the boxes, an input field adds other codes to treat as missing (`-9999, 99999`; separated by comma,
semicolon or space). A text that is not a number is refused with a message. A second field accepts texts
separated by “;” (for instance `inconnu; non renseigné`). When the layer is recognised by an adapter, its
documented codes are ticked, and its possible but ambiguous codes are proposed unticked. Adapters are
provided by separate extensions (see `docs/04-architecture-code.md`).

Unticking a box restores the original values. The choice is saved with the dashboard and replayed at export;
the export says how many values were processed. The source layer is never modified. Note: a year written as
text (`2026`) also becomes a number, its role remains to be confirmed.

#### Calculated fields and totals of related tables

The "Calculated fields…" button adds to the layer read fields that are used like the others: map, figures,
charts, filters, table, export. The layer is **not modified**: the values are calculated at every read and
every export, and only the definition is saved with the dashboard.

- **A QGIS expression**, typed or composed with the expression builder: `"actifs" / "pop" * 100`,
  `$area / 10000`, `if("pop" > 2000, 'urban', 'rural')`, `"pop" / sum("pop")`.
- **The total of a related table** (1-N relation): for each feature, the number of rows of another layer of
  the project that refer to it, or the sum, mean, minimum or maximum of one of their fields (the schools of a
  municipality, the dwellings of a district). If the QGIS project defines a **relation** to the layer, it is
  filled in; otherwise choose the two fields that match. A feature without rows counts zero (number, sum) or
  "no data" (mean, minimum, maximum).

A new field gets a proposed role, to be confirmed like the others. Removing a field removes from the
dashboard what used it, and lists it. A field that cannot be calculated (table removed, field renamed) is
explained under the button, and the export stops if it needs it. A related table removed from the project is
reported at once by a banner.

Good to know: calculated fields belong to the main layer; an expression does not read another calculated
field; values are calculated in the window, before the reading, which shows on a large layer. Prefer the
total of a related table to `relation_aggregate` or `aggregate`: it is faster and the working folder takes
the table with it.

#### Data quality report

The “Data quality report…” button is at the bottom of the Fields and cleaning step. In one click, all the
layers read are checked as they are: empty or incomplete fields, absence codes and texts, numbers stored as
text, inconsistent totals and total rows, percentages outside 0 to 100, duplicate rows, names and codes,
missing, invalid or identical geometries, coordinate reference system, layers without a source (notes,
citation field or metadata), fields without a unit or a year. Each finding gives its severity, the layers
concerned, the effect on the dashboard and a proposed action. “Export” saves it as a printable HTML page or as
CSV for a spreadsheet. Nothing is modified. These checks do not replace a review by the producer, and a
finding may be intended.

### 3. Map

These settings show when the map is chosen. The possible representations are shown as thumbnails. Second-rank
settings (denominator, classification, breaks, symbol size) are under **Advanced settings**.

- **Variable to map**: a count, a rate, a measure or a category.
- **Relative to**: an optional denominator. A count divided by another field becomes a rate, computed as a
  ratio of sums (never a mean of rates).
- **Representation**: the extension ranks the maps (recommended, possible, discouraged) and explains why.
  Example: a raw count as a choropleth is discouraged, because large areas dominate; proportional symbols or
  a rate are better. Impossible maps are not offered, their reason is shown.
- **QGIS layer style** (under Representation): the map takes what you set in the layer symbology (single
  symbol, categories, graduated, rule set): classes, labels, fill colours, outlines and, for points, size.
  This choice is offered first when the layer is classified. The style is read again at each export. The
  variable chosen above still drives the figures and the table. Limits: patterns, gradients and composite
  symbols are reduced to a fill and an outline; renderers without classes (heatmap, no symbols) are not
  taken; a feature that QGIS does not draw (value outside the classes, unticked category) is greyed out;
  colours computed by expression and rules limited to a scale range are not supported (untested); 100 classes
  at most.
- **QGIS layer diagrams** (under Representation, offered first when the layer has some): pie chart,
  histogram, stacked bars or text diagram set in the layer properties, with their fields, colours and size,
  read again at each export. Limits: attributes computed by expression are refused; a proportional size is
  recomputed on the fields shown, the QGIS size class is not taken; QGIS legend labels, outlines, orientation
  and placement are not taken; composite “stacked” diagrams (several diagrams per feature) are not supported.
- **Circle legend** (proportional symbols, coloured circles, pie charts of variable size): nested circles at
  the map scale. For the first two, the *Flannery compensation* box enlarges circles according to perceived
  size (radius to the power 0.57 instead of the square root): the area is then no longer exactly
  proportional. Dorling circles have no such legend.
- **Cartograms**: the area variable must be a positive count. Computed at export; filters and selection do
  not recompute the shapes, and compared maps reuse the same shapes. At most 1,500 features; the layout
  preview stays undistorted beyond 500. The contiguous cartogram is approximate: the export reports the gap
  when it exceeds 20%. A territory without a value keeps a neutral area (contiguous) or disappears from the
  map (Dorling).
- **Other representations** (under Representation, after the recommended choices; they are not assessed by
  the extension, and hand-typed breaks do not apply to them):
  - *Proportional circles coloured by a rate*: the area follows the variable, the colour follows the classes
    of a second variable (“Colour by”, divided by a denominator if needed);
  - *Pie charts* and *Bars on the map*: 2 to 8 ticked fields; pies with an area proportional to the total or
    of equal size; negative or missing values counted as zero;
  - *Stacked bars on the map*: the stacked fields; height proportional to the total or of equal size;
  - *Text diagram*: the values of 1 to 8 fields written on each feature, on the field colour;
  - *Dorling circles*: each territory becomes a circle with an area proportional to the variable, the circles
    move apart without overlapping; colour according to a second variable;
  - *Contiguous cartogram* (polygons): territories are distorted so that their area follows the variable,
    without separating from their neighbours; colour according to a second variable;
  - *Dot density* (polygons): one dot for a quantity, chosen or automatic; the position of the dots within the
    feature is random (20,000 dots at most);
  - *Bivariate choropleth* (polygons): two variables, three classes each, nine colours.
  Maps to compare placed next to one of these are choropleths or categories at their own scale.
- **Home tab**: first page of the dashboard, presenting the project in a few words. You type a tab title,
  **key facts** (one per line, “Label: value”: “Territory: 129 districts”), shown as cards, and a **formatted
  text**: `# title`, `## subtitle`, `**bold**`, `*italic*`, bulleted lists, links. No HTML is accepted: it is
  shown as text. “Pre-fill from the layer metadata” takes the abstract, licence and keywords of the layer
  (without overwriting anything). Left empty, the tab is not created. While composing, the “Formatted text”
  and “Key facts” text styles place the same elements elsewhere.
- **Sources of each table**: under the list of complementary tables (Data section), a “Sources of the chosen
  table” box takes one note per line. The Sources page files them under the title of each table, after those
  of the main layer.
- **Classification** (choropleth): quantiles, equal intervals or natural breaks (Jenks), 2 to 9 classes, or
  hand-typed breaks (“10 ; 20.5 ; 30”: limits between the classes, strictly increasing; the first class
  starts at the minimum, the last one goes to the maximum). The bounds are computed by QGIS on the values
  present. Features without data form a separate grey class.
- **Filter** and **chart by**: a category field, up to 1,000 distinct values (the municipalities of a
  department). Beyond 12 values, the filter list has a search box; a bar chart shows the first 15.
- **Layout**: “Single page” puts the map, legend, chart and table together; “Tabs” spreads them over Map,
  Analysis (chart and table) and Sources. In both cases there is a Sources tab. It is a starting point: the
  structure then lets you add as many tabs as you like (20 at most), rename them and file elements in them.
  Choosing another preset replaces these tabs.

The dashboard always contains the number of features, the total of the count or measure fields (two at
most), the map, the legend and the sources.

Under “Dashboard filters” (settings of the whole dashboard), tick up to 5 fields: these filters are at the
top of the page and apply to the whole dashboard. A category becomes a tick list with counts (several values
possible); a numeric field becomes two min/max sliders. The filters are in a bar under the header, visible on
all pages; “Reset” clears them. The counts of a list take the other filters into account.

**Overlaid layers** (map settings). To put another layer on top of the map (camps on governorates, facilities
on municipalities): choose it and “Overlay” (5 at most). Set its colour, its name in the legend, the field
shown on hover and, if needed, values shown with it. Only these fields and the shapes of the layer are
released. In the dashboard, the legend can hide each layer; it also appears in the SVG image of the map.
These layers are landmarks: they have no classes or totals, and do not follow the filters.

### 4. Figures

**Indicator catalogue.** “＋ Add” > “Figure from the catalogue…” offers ready-made cards based on your
numeric fields: number of features, totals, means, medians, extremes, densities (a count divided by an area
field), shares of one count in another, and changes between two years (fields ending with a year, such as
`REV_2009` and `REV_2019`). Tick what you want, “Add the ticked cards” puts them after yours. A ratio is
always a sum over a sum, never a mean of rates. “Keep this card in my catalogue” saves the chosen card in a
personal catalogue (“My indicators” section): it is offered in later dashboards whose fields have the same
names.

“＋ Add” > “Key figure” adds a figure on the next numeric field that has none; each figure is set on the
right when chosen. Each card shows one figure of the dashboard. To start with, the editor proposes some
(number of features, totals of the counts, ratio of the map). You can add (24 at most), delete or change
them: title, calculation (number, sum, mean, median, minimum, maximum, sum / sum ratio), field, unit,
decimals, subtitle and source shown. The current value is displayed for checking. Missing values are left
out; cards follow the filter and the selection. A card whose field is no longer numeric is marked ⚠ and
blocks preview and export until corrected.

**Change over time.** “Compare with (before)” names the same quantity at an earlier date: the card then writes
“▲ +4.7 % since 2014” under the value. A rate changes in points (“pt”). Only the features known at both dates
are used; the year is the one entered for the field, otherwise the one read in its name. When two fields differ
only by the year (`POP_2014`, `POP_2024`), the comparison is proposed by default; “(no change shown)” removes
it.

### 5. Charts

A chart needs no map. “＋ Add” > “Chart” proposes a form according to your data, to be set on the right:

- a **Sankey diagram** when a table (main layer or complementary table) has two columns named like an origin
  and a destination;
- a **pyramid** when two fields answer each other, such as men and women;
- a **pie chart** when fields are the components of a total, or when the categories form a whole (six at
  most, shares adding up to 100% or counts equal to a “Total” row); a partial list stays as bars;
- a **line** when the categories are at least four years;
- otherwise bars.

You can have 60 of them. Types:

- **Bars by category**: an indicator card (or the number of features) for each value of a category field,
  sorted from largest to smallest;
- **Breakdown across several fields**: for instance activities by area (one field per area);
- **Stacked** or **grouped bars**: a category (region…) split by several fields;
- **Pyramid**: two sides (men, women). Either the table has one row per age class (class field + one field
  per side), or each class has its pair of fields (“H_0_9”, “F_0_9”…);
- **Histogram**: distribution of a field, or of a rate (“Relative to”), in 3 to 40 classes of equal width.
  The classes are set on all features: the axis does not move when filtering. “Show as a share of the total”
  gives the share of features per class;
- **Box plots**: median, quartiles and whiskers (at 1.5 interquartile range) of a field or a rate, one box
  per category (30 at most) or a single one. Outliers are drawn apart and named on hover (“Point name”);
- **Ternary diagram**: tick three fields (activity sectors, age classes); each feature is a point placed
  according to their shares, coloured by a category if needed;
- **Lorenz curve**: concentration of a field, with the Gini index. “Relative to” is used as a weighting: for
  instance total income, weighted by population;
- **Rank-size**: values ranked from largest to smallest, logarithmic axes, with the fitted slope (positive
  values only).

**Flows**: from a flow table (one row per origin, destination and value), often added as a complementary
table. “Sankey diagram” links origins to destinations with proportional ribbons; “Origin-destination matrix”
crosses them in a coloured table. Values are summed by pair; beyond 12 origins or destinations, the smallest
are gathered into “Others”; rows without a positive value are left out. Under the chart, the Sankey writes
the total of the flows and the matrix a total; no total when the value is a percentage or a rate (name or
unit in “%”, or field declared “Rate”). Flows are not drawn on the map.

**Two overlaid pyramids** (the second with a black outline): “Compare two values of” a field (two
territories, two years in rows), or, for a pyramid with one row per class, two other fields (two years in
columns). As a share of the total, each pyramid is relative to its own total.

**Choosing the rows drawn.** For bars, pyramids, boxes and flows, the “Rows plotted” list shows the values of
the category (or the origins and destinations): untick those to leave out, for instance a total, a subset or
“Unknown”. No need to prepare another table. Rows left out are not drawn, but their values stay in the
exported data. Beyond 1,000 values, the list is not offered.

**Labels and values.** Long labels wrap (bars, Sankey). The matrix names its two entries after the origin and
destination fields (labels typed in “Fields”). A line writes its values as long as they do not overlap, the
others remaining on hover.

“Show as a share of the total” gives percentages (per bar for stacked bars). The values are sums over the
visible features: the chart follows the filter and the selection. A chart with a field that is no longer
numeric is marked ⚠ and blocks the export.

#### Click to filter

In the exported page, clicking a bar, a slice, a point of a line, a box or a row of
the table view of a chart filters the tab on that category, like the filter list of the same field; a
second click undoes it, and several values add up. The clicked chart keeps all its categories and
highlights the chosen value, recalled by a tag that one click removes. With the keyboard: Tab then Enter.
The box “Clicking a value filters the tab”, in the chart settings, turns this off. A click is only
offered if it changes **something else** in the tab: a chart on its own, with no map, figure, table or other
chart to filter, cannot be clicked. A clicked table row selects the feature.

**Complementary table**: in the Data section, “Add the table” reads another layer of the project (often a
table without geometry, for instance an age pyramid by region) next to the main layer. With a **join** (a
field of the table matching a field of the layer, for instance the region code), its charts and figure cards
follow the filter and the map selection; without a join, they always show the whole table. In the settings
of a figure or a chart, the “Data” list chooses the table. Numeric fields of a complementary table are
treated as measures, without confirmation.

**Table without geometry** (workbook, CSV): the dashboard has no map, only figures, charts and table. For a
spatial layer, “No map” under Representation does the same; no geometry is then exported.

### 6. Dashboard

With no element chosen, the right panel sets the whole: title, home tab (heading, key facts, text), starting
layout, filters at the top of the page and print format.

The preview shows the page as it will be exported, drawn in QGIS, without a browser. The tiles (map,
figures, charts, table, sources) sit on a 12-column grid.

**Header: logo and brand** (settings of the whole dashboard). “Choose a logo…” takes a PNG, JPG or SVG image
(500 KB at most), with an alternative text and, if you wish, a brand name shown next to it. The logo is shown
left of the title, in the preview, the exported page and in print. Its content is copied into the export
(`assets/img/`, under a number): the dashboard remains usable offline and the file path is not released. It
is kept with the saved dashboard, profiles and models. The extension provides no logo: only use images you
have the right to use.

**Dragging a field.** Under the structure, “Fields to drag onto the preview” lists the useful fields. Dropped
on the preview (or confirmed with Enter on the keyboard), a field opens a menu: figure, chart (one bar per
feature, total per category, distribution of values) or filter. The element is placed where you drop it, or
just below if the place is taken. A field whose role is still to be confirmed leads to the Fields section.

**The structure (on the left).**

- **＋ Add** places an element in the tab shown: map, key figure, figure from the catalogue, chart, filter,
  table, title, text, image or logo, group, or one more data table. No question is asked: default choices are
  made (never a technical identifier) and the settings of the element open on the right. Only an image asks
  you to choose its file.
- **＋ Tab** adds a tab; its name is typed on the right. The ▲ ▼ buttons move it.
- **Duplicate** and **Delete** act on the chosen element or tab. Deleting a tab does not delete its elements:
  they go to “Outside tabs”. The legend, sources, main table and home texts are only removed from the tab.
- **Move to a tab** sends the chosen elements (Ctrl + click for several) to another tab, or removes them from
  any tab without deleting them.

**The elements and their settings (on the right).**

- **Filter**: tick its fields and, if needed, the “Filtered elements” (none ticked: the whole tab). Each
  element only follows the filters that target it, plus those of the header; the choices of a tab stay when
  you change tab. With a complementary table, “Data read” chooses the table: a filter on it filters its tables
  and charts, and the map or the charts of the main layer through the join (a feature stays if one of its
  joined rows passes).
- **Table**: a table of rows from the main layer or a complementary table, with the ticked columns (12 at
  most). It follows the filters of its tab and the map selection (through the join for a complementary table),
  and exports to CSV.
- **Group**: a frame with a title, placed under the tiles. Put tiles entirely inside: when the group is moved,
  they follow.
- **Title, text, image**: style, alignment and text, or image and description (read by screen readers). PNG,
  JPEG, GIF, WebP or SVG images, 2 MB at most. Text is only formatted with the “Formatted text” style. At
  export, the image is copied into `assets/img/` under a number: neither its name nor its location on your
  computer are released. An image moved or deleted since blocks the export, with its name. In a model, image
  paths are written relative to the model file: copy the images with the model to find them on another
  computer.

**Arranging in the preview.**

- **Editing mode**: drag a tile to move it, its lower right corner to resize it; arrow keys to move by one
  cell, Shift + arrows for the size. “Undo” / “Redo” (Ctrl+Z / Ctrl+Y) and “Default layout”. A note reports
  overlapping tiles.
- **Several tiles**: Ctrl + click, or a box drawn with the mouse on the page, to choose several; Ctrl+A for
  all. They move together (mouse or arrows); “Align” aligns them left, right, top or bottom, gives them the
  same width or height (that of the last tile clicked), or distributes them (three tiles at least). Each
  operation is undone in one step.
- **Lock**: a locked tile (padlock) no longer moves or resizes, neither with the mouse, the keyboard, “Align”
  nor “Default layout”.
- **Add** a title, a text or an image (logo, illustration: PNG, JPEG, GIF, WebP or SVG, 2 MB at most) on the
  page shown. The chosen tile shows its properties: style (title or text), alignment and text, or image and
  description; “Delete” removes it. Adding and deleting are undone with Ctrl+Z.
- **Viewing mode**: drag the map, Ctrl + wheel to zoom, double click to recentre; a click on a feature selects
  it and the figures, charts and table are recomputed, as in the exported page. The filter bar takes the page
  filters: tick list with counts, or range (from… to…) for a numeric field with more than 12 values. Features
  left out disappear from the map. Going back to editing mode clears filters and selection.

An added filter goes to the top of the tab (tiles move down; to the bottom when a tile is locked), and
its list opens upwards when there is no room below.

The exported page follows the layout: columns proportional to the window width, heights adapted to the
content. A chart or table with less to show than its tile shrinks and the rest of the page moves up; a chart
longer than its tile enlarges it (16 rows more at most) instead of scrolling. Side-by-side tiles of the same
height stay so, and a tab with groups keeps the drawn layout. On a narrow screen, the tiles stack in reading
order.

#### Comparing maps

To put two years or two variables side by side: “＋ Add” > “Map” while a main map exists. The new map takes a
variable not yet mapped; choose on the right the variable and, if needed, a denominator. It is placed like
the other tiles (8 maps to compare at most) and carries its own legend.

- **Same scale as the main map**: same classes and colours, computed on the values of all the maps at this
  scale; same maximum area for proportional symbols; same categories. The legend says so. With a graduated
  QGIS style, its classes are applied to the other variable. Unticked: the map is classified on its own (in
  quantiles if the main map has hand-typed breaks). The box is ticked by itself only when both variables
  measure the same thing, within a year or a number (“POP_2009” and “POP_2019”); otherwise you decide.
- **Colours** (map classified on its own): “Automatic” takes those of the main map, except when the latter
  opposes two colours (a change around zero, for instance): a number or a share then takes a single ramp, and
  the two colours are only taken for negative and positive values. The choice can also be forced.
- Legend counts count what the map shows (territory and filters).
- Each map has its own zoom; in the exported page, “Link views” moves them together.
- Selecting a feature applies to all the maps and elements of its tab, not to other tabs.
- A filter placed in the tab can target only one of the maps.
- A main map is required. The values compared are fields of the same layer: two years must be in two columns
  (or filter each map by a year field).

### 7. Export

Before writing, the page shows the **released fields**, those that **stay on your computer** and the volume of
the attributes. Choose an empty folder or one to create: a non-empty folder is refused, nothing is
overwritten, except a previous export of the extension if you tick “Replace the previous export in this
folder”: it is only replaced once the new one is written. A ZIP copy can be added. The print format sets the
size (A4, A3, A5, US Letter) and orientation used by the “Print” button of the dashboard.

“Export” refuses what the preview cannot draw (for instance a map of a variable whose role is not confirmed)
and says why. Publish the **whole** folder: without the `assets` and `data` folders, or with JavaScript
disabled, the page only shows a warning.

After the export, the extension reads the folder back and compares it with the manifest. If there is a
difference, it removes what it has just written and reports it. The dashboard is also saved in the QGIS
project (`.qgz`).

**Generating a series.** “Generate a series: one dashboard per” writes a complete folder for each value of a
field (per county, per region…) and an `index.html` page listing them; 200 values at most. Each folder holds
only its features and the rows of joined tables attached to them. Map classes are computed folder by folder: to
compare colours from one folder to another, set manual thresholds (choropleth map). An earlier series is
regenerated in place with “Replace the previous export”; folders of values that have gone are left and
reported. Series are not available with geographic levels.

**Display**: bars (default), pie chart (shares of a whole: bars by category, breakdown across fields or
grouped bars with a single series; beyond 15 slices, the smallest are gathered into “Others”; values that are
already shares are not repeated) or line (categories in their order, years being put back in time order; one
line per series).

**Scatter plot**: one point per feature, placed according to two numeric fields (horizontal axis, vertical
axis); “Point name” gives the text shown on hover. Features without one of the two values are left out;
5,000 points at most.

**Time series**: a value (figure card or number of features) per year, month or day of a date field, in time
order, drawn as a line. The field must have the “date” role (Fields and cleaning section).

**Time filter**: a filter on a date field, in the header or placed in a tab, offers a “from … to …” range
instead of a list; dates are compared to the day.

## Using the exported folder

**Searching and comparing a feature.** Beyond 30 features, the list at the top of the map becomes a search by
name; the map moves to the feature found. A chosen feature (click, list or search) brings up the **Profile**
button: its figures next to those of the whole, with its rank and share of the total, printed with “Print the
profile”.

With geographic levels, the **Profile** button sits beside the territory lists: it is about the territory
chosen (region, department…), ranked among those of its level, or about the feature clicked on the map. The
profile of a territory holding several features shows the dashboard figures only: the other table columns
(shares, rates) do not add up.

Open `index.html` by double-clicking. The **tabs** (left and right arrows on the keyboard) change page; the
address `index.html#analysis` opens a tab directly. Without a mouse, the “All features” list at the top of
the map chooses a feature as a click would (with geographic levels, the territory lists do the same). The
wheel scrolls the page, even over a map: **Ctrl** (⌘ on Mac) **+ wheel** zooms, as the wheel alone does on an
enlarged map. A **click on a feature** selects it: indicators and table follow. The **filter** restricts
everything. “Reset” restores the view. The table shows 100 rows at most.

When all the tiles of a tab cite the same source, it is written once at the bottom of the tab. On a wide
screen, a map with nothing below it stays in view while the neighbouring column scrolls.

Each block is a **tile** with its title, source line and actions: “Recentre” and “Enlarge” for the map
(Escape to reduce), “Table” to read a chart as a table. The **⋯** button opens the export menu of the tile:
“Map image (SVG)” (the view shown, with its legend), and for a chart “Data (CSV, spreadsheet)”, “Vector image
(SVG)” or “Image (PNG)”. The CSV (separator “;”, UTF-8) opens directly in a spreadsheet; that of a table holds
all the rows. “Enlarge” redraws a chart at screen size. Units are entered in the editor: “Unit” field of a
figure card or a chart. The legend sits on the map. “Print” produces a paper version without filters or
buttons: the map is framed to the paper width and tables come out whole, over several pages if needed.

**Reading without relying on colour or the mouse.** The “Patterns” button in the header adds patterns and
outlines to classes and series, on the maps, legends and charts; it is on by itself when the system asks for
more contrast. The “Read the tooltip” lists open the tooltip of a feature of an overlaid layer, or of a unit
of a geographic level, without hovering. Limits: the groups of a scatter plot still differ by colour only,
and map images exported as SVG have no patterns.

To share, copy the whole folder (or the ZIP): everything is inside. The `geodashboard-export.json` file lists
each file with its SHA-256 fingerprint.

## What leaves your computer

Only the fields listed before the export are written, with the geometries (reprojected to WGS 84 and
simplified). The text of your data is shown as text, never executed. Local paths are not written. The folder
contains the Leaflet library (BSD-2, licence included) and makes no network request.

Note: geometries are simplified (tolerance of one five-thousandth of the diagonal of the extent, a setting
that is not exposed). Boundaries are kept between neighbours, but the line is no longer that of the source.

## Known limits

- The preview in QGIS does not stack tiles as on a narrow screen: only the exported page does.
- The export runs in the background with a progress bar and a “Cancel the export” button; a cancellation
  leaves no file. The outline simplification step cannot be interrupted: cancelling may take a few seconds on
  a large layer. The editor does not let you go back during the export, and closing it cancels the export;
  QGIS stays usable.
- Times measured on made-up polygons (32 vertices each), in Edge, on a desktop computer:

  | Features | Page opening | Filtering | Export from QGIS | Folder size |
  |---|---|---|---|---|
  | 1,000 | 1 s | instant | 1 s | 1 MB |
  | 10,000 | 3 s | 0.2 s | 4 s | 8 MB |
  | 50,000 | 5 s | 0.4 to 0.8 s | 15 s | 26 MB |
  | 150,000 | 10 s | 1 to 2.5 s | 70 s | 53 MB |

  Beyond a few tens of thousands of features, reduce the layer (selection, extent, grouping): the page still
  works but is slow, and the browser uses a lot of memory.
- Two languages: French and English. The online documentation is in French.

## Troubleshooting

Messages say what happened and what to do; the technical detail is in brackets. The plugin log is in
QGIS, “Log Messages” panel (View > Panels), tab “GeoDashboard Builder”: versions, reads, previews,
exports and errors, with no value from your data and no folder path. Attach it to a report.

A dashboard saved by version 1.1 does not open with a 1.0.x version, which says so. Dashboards from
1.0.x versions are taken over as they are. Version 1.1.0 opens a dashboard from 1.1.1; if it has calculated
fields, it reports them as unknown settings and cannot calculate them.

An interrupted save (crash, full disk, QGIS stopping) leaves the old file whole: the configuration, the
working folder manifest, profiles, catalogue, reports and ZIP files are written aside, then put in place in
one step.

| Message | Likely cause |
|---|---|
| “layer without geometry” / “lines” | Layer that cannot be mapped here |
| “First confirm the role of …” | Tick “Confirmed” (Fields and cleaning section) |
| “the folder … exists and is not empty” | Choose an empty or new folder |
| “at most 12” values per map | Too many categories for a category map |
| “empty class(es)” | Values repeated too often for this number of classes: ask for fewer |
| “export check failed” | The folder does not match the manifest; nothing is kept |


## Statistical layers described by a profile

Home > “From statistical layers”: tick the recognised layers, choose a profile if needed (titles, tabs,
translations) and an empty output folder, then “Propose a dashboard”. “Only prepare the layers” adds readable
layers to the project, one field per statistic.

Reading rules are created without writing code: “Manage profiles…” > “New reading rules…”, from a layer (one
column per statistic, or numbered slots). A curation (`curation.json`) and a translation table
(`curation_libelles.csv`) set titles, tabs, charts, figures and labels; “Import…” adds them to a profile.
Detailed format: `docs/profils.md` (in French).
