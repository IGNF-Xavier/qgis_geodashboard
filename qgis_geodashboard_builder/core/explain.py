"""Une erreur dite en clair : ce qui s'est passé et quoi faire ; le détail technique vient ensuite."""

from __future__ import annotations

import errno
import json

from . import journal
from .config import ConfigError
from .i18n import tr
from .issues import errors

_SHOWN = 3                      # problèmes d'un fichier cités au plus
_NOT_FOUND_WINERRORS = (2, 3, 53, 67)      # fichier, chemin, partage réseau, nom de partage


def explain(error: BaseException) -> tuple[str, str]:
    """(message pour l'utilisateur, détail technique ou « » quand le message dit déjà tout)."""
    detail = str(error)
    if isinstance(error, ConfigError):
        cause = [i.message for i in errors(error.issues) if i.code == "bad_json"]
        return _config(error), " ; ".join(cause)
    if isinstance(error, (UnicodeDecodeError, json.JSONDecodeError)):
        return tr("Ce fichier n'est pas un dashboard lisible (contenu incomplet, abîmé, ou autre type de "
                  "fichier). Choisissez un fichier .json enregistré par le plugin."), detail
    if isinstance(error, OSError) and error.errno is None and getattr(error, "winerror", None) is None:
        return detail, ""                        # message déjà rédigé par le plugin
    if isinstance(error, PermissionError):
        return tr("Écriture ou lecture refusée : le fichier est peut-être ouvert dans un autre programme, "
                  "ou le dossier est protégé. Fermez-le, ou choisissez un autre dossier."), detail
    if isinstance(error, OSError):
        if error.errno == errno.ENOENT or getattr(error, "winerror", None) in _NOT_FOUND_WINERRORS:
            return tr("Dossier ou fichier introuvable : vérifiez que le lecteur et le dossier existent, "
                      "puis choisissez un autre emplacement."), detail
        if error.errno == errno.ENOSPC:
            return tr("Disque plein : libérez de la place ou choisissez un autre disque."), detail
        return tr("Le système a refusé l'opération : vérifiez le dossier choisi, puis recommencez."), detail
    if isinstance(error, RuntimeError) and "has been deleted" in detail:
        return tr("Une couche a été retirée du projet. Choisissez une couche puis relisez les données."), \
            detail
    return detail, ""


def in_words(error: BaseException) -> str:
    """Le message, suivi du détail technique entre parenthèses s'il apprend quelque chose."""
    message, detail = explain(error)
    journal.failure("erreur signalée", error, "warning")
    return tr("{0} (détail technique : {1})").format(message, detail) if detail else message


def _codes(error: ConfigError) -> set[str]:
    return {issue.code for issue in errors(error.issues)}


def _config(error: ConfigError) -> str:
    codes = _codes(error)
    if "bad_json" in codes:
        return tr("Ce fichier n'est pas un dashboard lisible (contenu incomplet, abîmé, ou autre type de "
                  "fichier). Choisissez un fichier .json enregistré par le plugin.")
    if "future_version" in codes:
        return tr("Ce dashboard a été enregistré par une version plus récente du plugin. Mettez le plugin "
                  "à jour (menu Extensions de QGIS), puis rouvrez-le.")
    if "bad_format" in codes:
        return tr("Ce fichier n'est pas un dashboard de ce plugin. Choisissez un fichier enregistré avec "
                  "« Enregistrer comme modèle » ou « Enregistrer le dossier de travail ».")
    found = errors(error.issues)
    listed = " ; ".join(f"{i.where} : {i.message}" if i.where else i.message for i in found[:_SHOWN])
    if len(found) > _SHOWN:
        listed += " ; " + tr("et {0} autre(s)").format(len(found) - _SHOWN)
    return tr("Ce dashboard contient des réglages inutilisables : {0}. Corrigez le fichier, ou recréez le "
              "dashboard.").format(listed)
