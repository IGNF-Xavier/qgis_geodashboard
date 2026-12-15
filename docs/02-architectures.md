# B et C. Comparaison des architectures et recommandation

> **Décision prise : l'option C**, appliquée jusqu'à la version 0.20.1. Cette page garde la comparaison faite
> avant de coder ; le « constructeur visuel » qu'elle annonce absent existe depuis (mise en page native), et le
> ticket proposé à l'auteur de QGIS Dashboard n'a pas été ouvert dans ce projet.

## Options

**A. Étendre QGIS Dashboard** (contribution en amont, ou fork).
Ajouter profilage, cartographie thématique, export en dossier hors ligne.

**B. Plugin indépendant assemblant des composants existants.**
Dépendre de DataPlotly pour les graphiques et de qgis2web pour la carte.

**C. Plugin indépendant avec moteur autonome.**
Un cœur Python sans dépendance à QGIS, un format de configuration, un moteur web
statique ; seules des bibliothèques JavaScript tierces sont embarquées.

## Comparaison

| Critère | A | B | C |
|---|---|---|---|
| Délai jusqu'à une première démonstration | Court | Moyen | Moyen à long |
| Réutilisation de l'existant | Forte | Forte en apparence | Idées et bibliothèques |
| Maîtrise de l'export et des performances | Moyenne : moteur à refondre | Faible | Forte |
| Dépendance à des tiers | Forte (un auteur, ou fork à maintenir) | Forte (deux plugins non conçus comme API) | Faible |
| Testabilité sans QGIS | Partielle | Faible | Forte |
| Adaptateurs métiers sans toucher au moteur | À concevoir | Difficile | Natif |
| Coût de maintenance | Fork : élevé ; amont : faible mais non maîtrisé | Élevé | Moyen, proportionnel au périmètre |
| Risque principal | Désaccord de feuille de route | Ruptures à chaque mise à jour | Refaire ce qui existe |

## Recommandation : C [Recommandation]

Les écarts les plus importants avec notre besoin (export multi-fichiers, hors ligne,
cartographie thématique, profilage et recommandation) touchent le cœur de QGIS
Dashboard plutôt que sa périphérie. Les ajouter reviendrait à remplacer son moteur
d'export et à y greffer un moteur cartographique.

**Ce qui plaide contre**, et qu'il faut accepter en connaissance de cause :

- QGIS Dashboard propose déjà un constructeur visuel, que notre MVP n'aura pas.
- Un second plugin de dashboards fragmente l'offre.

**Différenciation à tenir** : « choisir la bonne carte et la diffuser proprement,
hors ligne », et non « composer des tuiles ». Si le besoin principal est la
composition libre dans QGIS, l'option A est meilleure.

**Avant de coder [Recommandation]** : ouvrir un ticket auprès de l'auteur de QGIS
Dashboard pour présenter le besoin. S'il souhaite intégrer l'export en dossier et la
cartographie thématique, réexaminer l'option A. Cette démarche est publique : elle
n'a pas été faite et attend votre accord.

Aucun fork n'est proposé.
