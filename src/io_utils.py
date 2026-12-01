"""
RiskPilot - entrées / sorties de données.

* génération du modèle de fichier (CSV / Excel) attendu en import ;
* lecture tolérante des fichiers déposés par l'utilisateur (CSV, XLSX) :
  correspondance des colonnes par libellé français **ou** par code technique,
  gestion des accents, des séparateurs et des nombres au format français ;
* contrôle de cohérence des données saisies ;
* jeu de démonstration (trois entreprises fictives sur trois exercices).
"""

from __future__ import annotations

import io
import re
import unicodedata
from typing import Any, Optional

import pandas as pd

from . import config as cfg
from .ratios import compute_aggregates, is_number, num

# --------------------------------------------------------------------------- #
# Normalisation des colonnes
# --------------------------------------------------------------------------- #

def _normaliser(texte: Any) -> str:
    """Minuscule, sans accent ni ponctuation : sert à rapprocher les en-têtes."""
    if texte is None:
        return ""
    txt = str(texte).strip().lower()
    txt = unicodedata.normalize("NFKD", txt)
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    txt = txt.replace("'", " ").replace("’", " ")
    txt = re.sub(r"[^a-z0-9]+", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def _alias_map() -> dict[str, str]:
    """Table de correspondance en-tête normalisé -> clé technique."""
    alias: dict[str, str] = {}
    for f in cfg.FIELDS:
        alias[_normaliser(f.key)] = f.key
        alias[_normaliser(f.label)] = f.key

    # synonymes fréquents rencontrés dans les liasses et exports comptables
    synonyms = {
        "chiffre_affaires": ["ca", "ventes", "chiffre affaires net",
                             "turnover", "revenus"],
        "achats_consommes": ["achats", "cout des ventes", "cogs",
                            "achats de marchandises", "consommations"],
        "charges_personnel": ["salaires et charges", "masse salariale",
                              "frais de personnel"],
        "charges_externes": ["services exterieurs", "autres achats et charges externes"],
        "dotations_amortissements": ["amortissements", "dotations",
                                    "amortissements et provisions"],
        "charges_financieres": ["interets", "frais financiers", "charges d interets"],
        "immobilisations_nettes": ["actif immobilise", "immobilisations",
                                  "immobilisations corporelles et incorporelles"],
        "creances_clients": ["clients", "creances clients", "comptes clients",
                            "debiteurs"],
        "tresorerie": ["disponibilites", "tresorerie actif", "banque et caisse",
                       "cash"],
        "capital_social": ["capital"],
        "reserves_report": ["reserves", "report a nouveau", "reserves et report"],
        "dettes_financieres_lt": ["emprunts", "dettes financieres", "dettes bancaires",
                                 "emprunts bancaires"],
        "concours_bancaires": ["decouvert", "concours bancaires", "credits de campagne"],
        "dettes_fournisseurs": ["fournisseurs", "comptes fournisseurs", "crediteurs"],
        "dettes_fiscales_sociales": ["dettes sociales", "dettes fiscales", "tva et is"],
        "annee": ["exercice", "annee", "periode", "year"],
        "effectif": ["nombre de salaries", "salaries", "headcount"],
        "prev_ca": ["ca n 1", "chiffre d affaires precedent", "ca precedent"],
        "entreprise": ["raison sociale", "nom", "societe", "company"],
        "secteur": ["activite", "secteur d activite", "branche"],
    }
    for key, variants in synonyms.items():
        for v in variants:
            alias.setdefault(_normaliser(v), key)
    return alias


ALIASES = _alias_map()


def normaliser_colonnes(df: pd.DataFrame) -> pd.DataFrame:
    """Renomme les colonnes du fichier importé avec les clés techniques."""
    mapping: dict[Any, str] = {}
    inconnues: list[Any] = []
    for col in df.columns:
        key = ALIASES.get(_normaliser(col))
        if key:
            # évite les doublons de clé
            if key in mapping.values():
                continue
            mapping[col] = key
        else:
            inconnues.append(col)

    df = df.rename(columns=mapping)
    df = df.loc[:, ~df.columns.duplicated()]
    df.attrs["colonnes_inconnues"] = inconnues

    # conversion numérique des colonnes connues
    for key in mapping.values():
        field = cfg.FIELD_BY_KEY.get(key)
        if field is None:
            continue
        if field.kind == "bool":
            df[key] = df[key].apply(_to_bool)
        elif field.kind == "count":
            df[key] = df[key].apply(lambda v: int(num(v)))
        elif field.kind != "text":
            df[key] = df[key].apply(lambda v: float(num(v)))
    return df


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    txt = _normaliser(value)
    return txt in {"1", "oui", "yes", "true", "vrai", "x", "y", "o"}


# --------------------------------------------------------------------------- #
# Lecture des fichiers
# --------------------------------------------------------------------------- #

def lire_fichier(nom: str, contenu: bytes) -> pd.DataFrame:
    """Lit un CSV ou XLSX et retourne un DataFrame aux clés techniques."""
    extension = (nom or "").lower().rsplit(".", 1)[-1] if "." in (nom or "") else ""

    if extension in {"xlsx", "xls", "xlsm"}:
        df = pd.read_excel(io.BytesIO(contenu), sheet_name=0)
    else:
        buffer = io.BytesIO(contenu)
        last_error: Optional[Exception] = None
        for encodage in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                buffer.seek(0)
                df = pd.read_csv(buffer, sep=None, engine="python", encoding=encodage)
                break
            except Exception as exc:  # pragma: no cover - dépend du fichier
                last_error = exc
                try:
                    buffer.seek(0)
                    df = pd.read_csv(buffer, sep=";", encoding=encodage)
                    break
                except Exception as exc2:
                    last_error = exc2
        else:  # pragma: no cover
            raise ValueError(f"Lecture impossible du fichier : {last_error}")

    df = df.dropna(how="all")
    df.columns = [str(c).strip() for c in df.columns]
    return normaliser_colonnes(df)


# --------------------------------------------------------------------------- #
# Modèle de fichier et export
# --------------------------------------------------------------------------- #

def _ligne_modele(annee: int, second_exercice: bool = False) -> dict:
    ligne: dict[str, Any] = {}
    for f in cfg.FIELDS:
        if f.kind == "bool":
            ligne[f.label] = "non"
        elif f.kind == "percent":
            ligne[f.label] = float(f.default)
        elif f.kind == "count":
            ligne[f.label] = int(f.default)
        else:
            ligne[f.label] = float(f.default)
    ligne["Exercice (année)"] = annee
    if second_exercice:
        ligne["Chiffre d'affaires net"] = 9_500_000.0
        ligne["Chiffre d'affaires de l'exercice précédent"] = 8_900_000.0
        ligne["Trésorerie et équivalents"] = 350_000.0
        ligne["Créances clients et comptes rattachés"] = 1_800_000.0
        ligne["Dettes fournisseurs"] = 1_250_000.0
    else:
        ligne["Chiffre d'affaires de l'exercice précédent"] = 8_900_000.0
    return ligne


def modele_fichier(nb_lignes: int = 2) -> pd.DataFrame:
    """Modèle de saisie multi-exercices (colonnes = libellés français)."""
    annee = int(num(cfg.FIELD_BY_KEY["annee"].default, 2025.0))
    lignes = [_ligne_modele(annee - 1, second_exercice=True)]
    if nb_lignes > 1:
        lignes.append(_ligne_modele(annee))
    while len(lignes) < nb_lignes:
        lignes.append(_ligne_modele(annee + len(lignes) - 1))
    return pd.DataFrame(lignes)


def modele_fichier_complet() -> pd.DataFrame:
    """
    Jeu d'exemple documenté (libellés français) : trois entreprises fictives sur
    trois exercices, directement réimportable pour découvrir l'outil.
    """
    return renommer_libelles(exemple_portefeuille())


def renommer_libelles(df: pd.DataFrame) -> pd.DataFrame:
    """Remplace les clés techniques par les libellés français (export/affichage)."""
    mapping = {f.key: f.label for f in cfg.FIELDS}
    mapping["entreprise"] = "Entreprise"
    mapping["secteur"] = "Secteur d'activité"
    out = df.rename(columns=mapping)
    # ordre lisible : identifiants puis postes comptables
    debut = [c for c in ("Entreprise", "Secteur d'activité", "Exercice (année)")
             if c in out.columns]
    autres = [c for c in out.columns if c not in debut]
    return out[debut + autres]


def renommer_cles(df: pd.DataFrame) -> pd.DataFrame:
    """Opération inverse (pratique pour les tests)."""
    inverse = {f.label: f.key for f in cfg.FIELDS}
    inverse["Entreprise"] = "entreprise"
    inverse["Secteur d'activité"] = "secteur"
    return df.rename(columns=inverse)


def csv_bytes(df: pd.DataFrame, sep: str = ";") -> bytes:
    """Export CSV compatible Excel français (séparateur point-virgule, BOM)."""
    export = df.copy()
    for col in export.columns:
        if export[col].apply(lambda v: isinstance(v, (dict, list))).any():
            export = export.drop(columns=[col])
    texte = export.to_csv(index=False, sep=sep, decimal=",", encoding="utf-8-sig")
    return texte.encode("utf-8-sig")


def excel_bytes(feuilles: dict[str, pd.DataFrame]) -> bytes:
    """Export multi-onglets au format XLSX."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for nom, df in feuilles.items():
            propre = df.copy()
            for col in propre.columns:
                if propre[col].apply(lambda v: isinstance(v, (dict, list))).any():
                    propre = propre.drop(columns=[col])
            nom_feuille = re.sub(r"[\\/*?:\[\]]", "-", str(nom))[:31] or "Feuille"
            propre.to_excel(writer, sheet_name=nom_feuille, index=False)
    return buffer.getvalue()


# --------------------------------------------------------------------------- #
# Contrôles de cohérence
# --------------------------------------------------------------------------- #

def controler_donnees(data: dict, seuil_relatif: float = 0.01) -> list[dict]:
    """Retourne la liste des anomalies détectées dans une saisie."""
    alertes: list[dict] = []
    agg = compute_aggregates(data)

    # 1. équilibre du bilan
    ecart = agg["ecart_bilan"]
    reference = max(abs(num(agg["total_actif"])), 1.0)
    if abs(ecart) > max(1000.0, seuil_relatif * reference):
        alertes.append({
            "niveau": "eleve" if abs(ecart) > 0.05 * reference else "moyen",
            "message": (
                f"Le bilan n'est pas équilibré : actif = {num(agg['total_actif']):,.0f} "
                f"contre passif = {num(agg['total_passif']):,.0f} "
                f"(écart de {ecart:,.0f}). Ajustez les « autres passifs circulants » "
                "ou vérifiez les postes saisis."
            ),
        })

    # 2. valeurs négatives impossibles
    for key in ("chiffre_affaires", "stocks", "creances_clients", "tresorerie",
                "immobilisations_nettes", "capital_social"):
        if num(data.get(key)) < 0:
            alertes.append({
                "niveau": "moyen",
                "message": f"« {cfg.FIELD_LABELS.get(key, key)} » est négatif ; "
                           "vérifiez la saisie.",
            })

    # 3. cohérence du compte de résultat
    if num(agg["chiffre_affaires"]) <= 0:
        alertes.append({
            "niveau": "critique",
            "message": "Le chiffre d'affaires est nul ou négatif : les ratios de "
                       "rentabilité et de rotation ne pourront pas être calculés.",
        })

    if num(agg["ebe"]) < 0:
        alertes.append({
            "niveau": "critique",
            "message": "L'EBE est négatif : l'exploitation consomme de la trésorerie.",
        })

    if num(agg["capitaux_propres"]) < 0:
        alertes.append({
            "niveau": "critique",
            "message": "Les capitaux propres sont négatifs : la continuité "
                       "d'exploitation est à examiner sans délai.",
        })

    # 4. taux d'IS
    taux = num(data.get("taux_is"), 0.2)
    if taux > 1:
        taux = taux / 100.0
    if taux < 0 or taux > 0.60:
        alertes.append({
            "niveau": "moyen",
            "message": "Le taux d'impôt sur les sociétés saisi paraît hors normes "
                       "(attendu entre 0 et 60 %).",
        })

    # 5. complétude
    essentielles = [f for f in cfg.FIELDS if f.essential and f.kind != "bool"]
    manquantes = [f.label for f in essentielles
                  if data.get(f.key) in (None, "") ]
    if manquantes:
        alertes.append({
            "niveau": "info",
            "message": "Champs non renseignés : " + ", ".join(manquantes[:6])
                       + ("…" if len(manquantes) > 6 else ""),
        })

    return alertes


# --------------------------------------------------------------------------- #
# Jeux de démonstration
# --------------------------------------------------------------------------- #

def _ligne_societe(
    nom: str,
    secteur: str,
    annee: int,
    ca: float,
    marge_ebe: float,
    autonomie: float,
    levier: float,
    dso: float,
    dio: float,
    dpo: float,
    objectif_tresorerie_jours: float,
    **extra: Any,
) -> dict:
    """Construit une ligne complète cohérente à partir d'agrégats cibles."""
    achats = ca * 0.55
    personnel = ca * 0.22
    impots_taxes = ca * 0.01
    externes = ca - achats - personnel - impots_taxes - ca * marge_ebe
    ebe = ca * marge_ebe
    dotations = max(ca * 0.025, 1000.0)
    immo = max(ca * 0.35, 1000.0)

    clients = ca * dso / 365.0
    stocks = achats * dio / 365.0
    fournisseurs = achats * dpo / 365.0
    autres_actifs = ca * 0.02
    # la trésorerie ne peut pas être négative au bilan : le besoin résiduel est
    # porté par les concours bancaires courants
    jours_tresorerie = max(objectif_tresorerie_jours, 0.5)
    tresorerie = ca * jours_tresorerie / 365.0
    decouvert_supplementaire = max(0.0, -objectif_tresorerie_jours) * ca / 365.0

    actif_circulant = clients + stocks + autres_actifs + tresorerie
    total_actif = immo + actif_circulant
    capitaux_propres = total_actif * autonomie

    charges_fin = ca * 0.012 + max(immo, 1) * 0.005
    rai = ebe - dotations - charges_fin
    impot = max(0.0, rai) * 0.20
    resultat_net = rai - impot

    dettes_fin_total = max(capitaux_propres, total_actif * 0.12) * levier
    dettes_fin_total = max(dettes_fin_total, 0.0)
    concours = min(dettes_fin_total * 0.20, ca * 0.03) + decouvert_supplementaire
    dettes_fin_lt = max(dettes_fin_total - concours, 0.0)

    fiscales_sociales = ca * 0.045
    autres_passifs = ca * 0.015

    passif_circulant = fournisseurs + fiscales_sociales + autres_passifs + concours
    total_passif = capitaux_propres + dettes_fin_lt + passif_circulant
    # ajustement d'équilibre : le solde va sur les autres passifs circulants
    autres_passifs += total_actif - total_passif

    ligne = {
        "entreprise": nom,
        "secteur": secteur,
        "annee": annee,
        "chiffre_affaires": ca,
        "achats_consommes": achats,
        "charges_personnel": personnel,
        "charges_externes": externes,
        "impots_taxes": impots_taxes,
        "dotations_amortissements": dotations,
        "charges_financieres": charges_fin,
        "taux_is": 0.20,
        "immobilisations_nettes": immo,
        "stocks": stocks,
        "creances_clients": clients,
        "autres_actifs_circulants": autres_actifs,
        "tresorerie": tresorerie,
        "capital_social": max(total_actif * 0.20, 50_000.0),
        "reserves_report": capitaux_propres - max(total_actif * 0.20, 50_000.0) - resultat_net,
        "dettes_financieres_lt": dettes_fin_lt,
        "concours_bancaires": concours,
        "dettes_fournisseurs": fournisseurs,
        "dettes_fiscales_sociales": fiscales_sociales,
        "autres_passifs_circulants": autres_passifs,
        "effectif": int(max(ca / 180_000, 3)),
        "prev_ca": 0.0,
        "part_top_client": 0.15,
        "retard_fournisseurs_jours": 0,
        "age_entreprise": 12,
    }
    ligne.update(extra)
    return ligne


def exemple_portefeuille(nom: str = "Démonstration") -> pd.DataFrame:
    """
    Trois entreprises fictives sur trois exercices :

    * **BâtiPro Construction** — BTP, situation saine ;
    * **Nova Distribution** — commerce, croissance mais trésorerie tendue ;
    * **Atelier du Littoral** — industrie, dégradation avancée.
    """
    lignes: list[dict] = []

    # 1. BâtiPro Construction : saine, marge correcte, faible endettement
    for i, annee in enumerate((2023, 2024, 2025)):
        ca = 11_000_000 * (1.04 ** i)
        lignes.append(_ligne_societe(
            "BâtiPro Construction", "BTP / construction", annee,
            ca=ca, marge_ebe=0.085 + 0.005 * i, autonomie=0.34,
            levier=0.85, dso=72, dio=25, dpo=68,
            objectif_tresorerie_jours=26,
            part_top_client=0.12, age_entreprise=22, effectif=95,
        ))

    # 2. Nova Distribution : rentabilité faible, DSO très élevé, levier lourd
    for i, annee in enumerate((2023, 2024, 2025)):
        ca = 8_000_000 * (1.07 ** i)
        lignes.append(_ligne_societe(
            "Nova Distribution", "Commerce / distribution", annee,
            ca=ca, marge_ebe=0.042 - 0.006 * i, autonomie=0.19 - 0.02 * i,
            levier=2.4 + 0.3 * i, dso=88 + 7 * i, dio=70, dpo=52,
            objectif_tresorerie_jours=8 - 2 * i,
            part_top_client=0.34, retard_fournisseurs_jours=35 + 10 * i,
            sig_incidents_bancaires=(i >= 1), age_entreprise=9, effectif=64,
        ))

    # 3. Atelier du Littoral : EBE négatif, trésorerie nulle, capitaux propres laminés
    for i, annee in enumerate((2023, 2024, 2025)):
        ca = 5_200_000 * (0.88 ** i)
        lignes.append(_ligne_societe(
            "Atelier du Littoral", "Industrie manufacturière", annee,
            ca=ca, marge_ebe=0.015 - 0.055 * i, autonomie=0.16 - 0.09 * i,
            levier=3.2 + 0.9 * i, dso=104 + 8 * i, dio=125,
            dpo=44 - 4 * i, objectif_tresorerie_jours=-3 * (i + 1),
            part_top_client=0.52, retard_fournisseurs_jours=45 + 15 * i,
            sig_incidents_bancaires=(i >= 1),
            sig_pertes_recurrentes=(i >= 1),
            sig_perte_client_majeur=(i == 2),
            age_entreprise=31,
        ))

    df = pd.DataFrame(lignes)
    for col in ("sig_incidents_bancaires", "sig_pertes_recurrentes",
                "sig_perte_client_majeur", "sig_retards_salaires",
                "sig_dettes_fiscales_impayees", "sig_contentieux",
                "sig_depart_dirigeant", "sig_effectif_en_baisse",
                "sig_audit_reserves"):
        if col in df.columns:
            df[col] = df[col].fillna(False).astype(bool)
        else:
            df[col] = False
    df = df.drop(columns=[c for c in ("sig_effort",) if c in df.columns])

    # croissance : chaque exercice connaît le CA de l'exercice précédent
    ordre = {nom: i for i, nom in enumerate(
        ["BâtiPro Construction", "Nova Distribution", "Atelier du Littoral"]
    )}
    df["_ordre"] = df["entreprise"].map(ordre).fillna(99)
    df = df.sort_values(["_ordre", "annee"]).drop(columns="_ordre").reset_index(drop=True)
    df["prev_ca"] = df.groupby("entreprise")["chiffre_affaires"].shift(1)
    df["prev_ca"] = df["prev_ca"].fillna(0.0)
    return df
