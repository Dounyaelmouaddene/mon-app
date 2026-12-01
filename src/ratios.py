"""
RiskPilot - retraitement comptable et calcul des ratios.

Le module transforme la saisie brute (postes de bilan et de compte de résultat)
en :
  1. agrégats comptables (soldes intermédiaires de gestion, totaux de bilan) ;
  2. ratios financiers normalisés correspondant aux spécifications de
     :mod:`src.config` (RATIO_SPECS) ;
  3. composantes du score d'Altman.

Toutes les divisions sont protégées : un ratio dont le dénominateur est nul
(ou non calculable) vaut ``None`` et sera simplement ignoré dans le score, dont
les pondérations sont renormalisées en conséquence.
"""

from __future__ import annotations

import math
from typing import Any, Optional

from . import config as cfg

# --------------------------------------------------------------------------- #
# Utilitaires numériques
# --------------------------------------------------------------------------- #

Number = Optional[float]


def num(value: Any, default: float = 0.0) -> float:
    """Convertit une valeur quelconque en float utilisable."""
    if value is None:
        return default
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        f = float(value)
        return f if math.isfinite(f) else default
    if isinstance(value, str):
        txt = value.strip().replace(" ", "").replace("\u202f", "")
        # tolérance : "1 234,56" (format français) ou "1,234.56"
        if "," in txt and "." in txt:
            txt = txt.replace(",", "")
        else:
            txt = txt.replace(",", ".")
        txt = txt.replace("%", "")
        try:
            f = float(txt)
            return f if math.isfinite(f) else default
        except ValueError:
            return default
    return default


def sdiv(numerator: Any, denominator: Any) -> Number:
    """Division sécurisée : ``None`` si le dénominateur est nul ou non fini."""
    n = num(numerator, float("nan"))
    d = num(denominator, float("nan"))
    if not math.isfinite(n) or not math.isfinite(d) or d == 0:
        return None
    result = n / d
    return result if math.isfinite(result) else None


def ratio_safe(numerator: Any, denominator: Any, factor: float = 1.0) -> Number:
    value = sdiv(numerator, denominator)
    return None if value is None else value * factor


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) \
        and math.isfinite(float(value))


# --------------------------------------------------------------------------- #
# Agrégats comptables
# --------------------------------------------------------------------------- #

def compute_aggregates(data: dict) -> dict:
    """Construit les soldes de gestion et les totaux de bilan."""
    g = data.get

    ca = num(g("chiffre_affaires"))
    achats = num(g("achats_consommes"))
    personnel = num(g("charges_personnel"))
    externes = num(g("charges_externes"))
    impots_taxes = num(g("impots_taxes"))
    dotations = num(g("dotations_amortissements"))
    charges_fin = num(g("charges_financieres"))
    taux_is = num(g("taux_is"), 0.20)
    if taux_is > 1:  # tolérance si l'utilisateur saisit 20 au lieu de 0,20
        taux_is = taux_is / 100.0
    taux_is = min(max(taux_is, 0.0), 0.60)

    # --- Soldes intermédiaires de gestion ---------------------------------- #
    valeur_ajoutee = ca - achats - externes
    ebe = valeur_ajoutee - personnel - impots_taxes
    resultat_exploitation = ebe - dotations
    resultat_avant_impot = resultat_exploitation - charges_fin
    impot = max(0.0, resultat_avant_impot) * taux_is
    resultat_net = resultat_avant_impot - impot
    caf = resultat_net + dotations  # capacité d'autofinancement

    # --- Bilan ------------------------------------------------------------- #
    stocks = num(g("stocks"))
    clients = num(g("creances_clients"))
    autres_actifs = num(g("autres_actifs_circulants"))
    tresorerie = num(g("tresorerie"))
    immos = num(g("immobilisations_nettes"))

    capital = num(g("capital_social"))
    reserves = num(g("reserves_report"))
    dettes_fin_lt = num(g("dettes_financieres_lt"))
    concours = num(g("concours_bancaires"))
    fournisseurs = num(g("dettes_fournisseurs"))
    fiscales_sociales = num(g("dettes_fiscales_sociales"))
    autres_passifs = num(g("autres_passifs_circulants"))

    actif_circulant = stocks + clients + autres_actifs + tresorerie
    total_actif = immos + actif_circulant

    passif_circulant = concours + fournisseurs + fiscales_sociales + autres_passifs
    dettes_financieres = dettes_fin_lt + concours
    total_dettes = passif_circulant + dettes_fin_lt
    capitaux_propres = capital + reserves + resultat_net
    total_passif = capitaux_propres + total_dettes

    # BFR d'exploitation (hors trésorerie et hors concours bancaires)
    bfr = (stocks + clients + autres_actifs) - (fournisseurs + fiscales_sociales + autres_passifs)

    capitaux_permanents = capitaux_propres + dettes_fin_lt
    fonds_roulement = capitaux_permanents - immos
    tresorerie_nette = tresorerie - concours

    return {
        "chiffre_affaires": ca,
        "achats_consommes": achats,
        "charges_personnel": personnel,
        "charges_externes": externes,
        "impots_taxes": impots_taxes,
        "dotations_amortissements": dotations,
        "charges_financieres": charges_fin,
        "taux_is": taux_is,
        "valeur_ajoutee": valeur_ajoutee,
        "ebe": ebe,
        "resultat_exploitation": resultat_exploitation,
        "resultat_avant_impot": resultat_avant_impot,
        "impot": impot,
        "resultat_net": resultat_net,
        "caf": caf,
        # bilan
        "immobilisations_nettes": immos,
        "stocks": stocks,
        "creances_clients": clients,
        "autres_actifs_circulants": autres_actifs,
        "tresorerie": tresorerie,
        "actif_circulant": actif_circulant,
        "total_actif": total_actif,
        "capital_social": capital,
        "reserves_report": reserves,
        "capitaux_propres": capitaux_propres,
        "dettes_financieres_lt": dettes_fin_lt,
        "concours_bancaires": concours,
        "dettes_financieres": dettes_financieres,
        "dettes_fournisseurs": fournisseurs,
        "dettes_fiscales_sociales": fiscales_sociales,
        "autres_passifs_circulants": autres_passifs,
        "passif_circulant": passif_circulant,
        "total_dettes": total_dettes,
        "total_passif": total_passif,
        # équilibre
        "ecart_bilan": total_actif - total_passif,
        "ecart_bilan_relatif": sdiv(total_actif - total_passif, total_actif),
        # indicateurs de trésorerie
        "bfr": bfr,
        "fonds_roulement": fonds_roulement,
        "tresorerie_nette": tresorerie_nette,
        "capitaux_permanents": capitaux_permanents,
    }


# --------------------------------------------------------------------------- #
# Ratios
# --------------------------------------------------------------------------- #

def compute_ratios(data: dict, prev_ca: Number = None) -> dict:
    """
    Calcule l'ensemble des ratios suivis.

    ``prev_ca`` permet de calculer la croissance : il est déduit de l'historique
    importé, ou du champ ``prev_ca`` de la saisie.
    """
    agg = compute_aggregates(data)

    ca = agg["chiffre_affaires"]
    effectif = num(data.get("effectif"))
    if prev_ca is None:
        prev_ca = data.get("prev_ca")
    prev_ca = num(prev_ca, 0.0) or None

    achats = agg["achats_consommes"]

    ratios: dict[str, Number] = {
        # --- liquidité ------------------------------------------------------ #
        "liquidite_generale": sdiv(agg["actif_circulant"], agg["passif_circulant"]),
        "liquidite_immediate": sdiv(
            agg["creances_clients"] + agg["tresorerie"], agg["passif_circulant"]
        ),
        "tresorerie_jours_ca": ratio_safe(agg["tresorerie"], ca, 365.0),
        "bfr_jours_ca": ratio_safe(agg["bfr"], ca, 365.0),
        # --- structure ------------------------------------------------------ #
        "autonomie_financiere": sdiv(agg["capitaux_propres"], agg["total_actif"]),
        "levier_dettes_fin_cp": sdiv(agg["dettes_financieres"], agg["capitaux_propres"]),
        "capacite_remboursement": sdiv(agg["dettes_financieres"], agg["ebe"]),
        "poids_dettes_financieres": sdiv(agg["dettes_financieres"], agg["total_passif"]),
        # --- rentabilité ---------------------------------------------------- #
        "marge_ebe": sdiv(agg["ebe"], ca),
        "marge_nette": sdiv(agg["resultat_net"], ca),
        "roe": sdiv(agg["resultat_net"], agg["capitaux_propres"]),
        "roce": sdiv(
            agg["resultat_exploitation"],
            agg["capitaux_propres"] + agg["dettes_financieres"],
        ),
        # --- gestion -------------------------------------------------------- #
        "dso": ratio_safe(agg["creances_clients"], ca, 365.0),
        "dio": ratio_safe(agg["stocks"], achats, 365.0),
        "dpo": ratio_safe(agg["dettes_fournisseurs"], achats, 365.0),
        "rotation_actif": sdiv(ca, agg["total_actif"]),
        # --- croissance ----------------------------------------------------- #
        "croissance_ca": sdiv(ca - prev_ca, prev_ca) if prev_ca else None,
        "ca_par_salarie": sdiv(ca, effectif),
    }

    dso, dio, dpo = ratios["dso"], ratios["dio"], ratios["dpo"]
    ratios["cycle_conversion"] = (
        None if None in (dso, dio, dpo) else dso + dio - dpo
    )

    # --- conventions sur les dénominateurs négatifs ------------------------- #
    # Un rapport dont le dénominateur est négatif (capitaux propres ou EBE
    # négatifs) devient trompeur : on le remplace par une valeur de rupture
    # explicitement défavorable.
    if agg["capitaux_propres"] <= 0:
        if num(agg["dettes_financieres"]) > 0:
            ratios["levier_dettes_fin_cp"] = 99.0
        ratios["roe"] = -9.99
        ratios["roce"] = -0.50
    if agg["ebe"] <= 0 and num(agg["dettes_financieres"]) > 0:
        ratios["capacite_remboursement"] = 99.0  # convention : non remboursable

    ratios["_aggregates"] = agg  # type: ignore[assignment]
    return ratios


def clean_ratios(ratios: dict) -> dict:
    """Retire les clés techniques et les valeurs non numériques."""
    return {
        k: v
        for k, v in ratios.items()
        if not k.startswith("_") and is_number(v)
    }


# --------------------------------------------------------------------------- #
# Score d'Altman
# --------------------------------------------------------------------------- #

def compute_altman(data: dict, agg: Optional[dict] = None) -> dict:
    """
    Calcule les composantes du score d'Altman Z'-Score (entreprises non cotées,
    Altman 1983) et du Z''-Score (Altman, Hartzell & Peck 1995, adapté aux
    entreprises de services et aux marchés émergents).

    Z'  = 0,717·X1 + 0,847·X2 + 3,107·X3 + 0,420·X4 + 0,998·X5
    Z'' = 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4
    """
    agg = agg or compute_aggregates(data)
    ta = agg["total_actif"]

    x1 = sdiv(agg["bfr"], ta)                       # fonds de roulement / actif
    x2 = sdiv(agg["reserves_report"], ta)           # réserves / actif
    x3 = sdiv(agg["resultat_exploitation"], ta)     # résultat d'exploitation / actif
    x4 = sdiv(agg["capitaux_propres"], agg["total_dettes"])  # fonds propres / dettes
    x5 = sdiv(agg["chiffre_affaires"], ta)          # rotation

    components = {"X1": x1, "X2": x2, "X3": x3, "X4": x4, "X5": x5}

    z_prime = None
    if None not in (x1, x2, x3, x4, x5):
        z_prime = (0.717 * x1 + 0.847 * x2 + 3.107 * x3
                   + 0.420 * x4 + 0.998 * x5)

    z_double_prime = None
    if None not in (x1, x2, x3, x4):
        z_double_prime = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4

    zone = None
    if z_prime is not None:
        for z in cfg.ALTMAN_ZONES:
            if z_prime >= z["min"]:
                zone = z
                break

    return {
        "components": components,
        "z_prime": z_prime,
        "z_double_prime": z_double_prime,
        "zone": zone,
        "pd": altman_pd(z_prime) if z_prime is not None else None,
    }


def altman_pd(z: float) -> float:
    """Convertit un Z'-Score en probabilité de défaut indicative (interpolation)."""
    curve = cfg.ALTMAN_PD_CURVE
    if z <= curve[0][0]:
        return curve[0][1]
    if z >= curve[-1][0]:
        return curve[-1][1]
    for (z0, p0), (z1, p1) in zip(curve, curve[1:]):
        if z0 <= z <= z1:
            if z1 == z0:
                return p1
            t = (z - z0) / (z1 - z0)
            return round(p0 + t * (p1 - p0), 4)
    return curve[-1][1]


# --------------------------------------------------------------------------- #
# Lecture des agrégats en un DataFrame (pour l'affichage)
# --------------------------------------------------------------------------- #

AGGREGATE_LABELS: list[tuple[str, str, str]] = [
    # (clé, libellé, nature)
    ("chiffre_affaires", "Chiffre d'affaires", "resultat"),
    ("valeur_ajoutee", "Valeur ajoutée", "resultat"),
    ("ebe", "Excédent brut d'exploitation (EBE)", "resultat"),
    ("resultat_exploitation", "Résultat d'exploitation", "resultat"),
    ("charges_financieres", "Charges financières", "resultat"),
    ("resultat_net", "Résultat net", "resultat"),
    ("caf", "Capacité d'autofinancement (CAF)", "resultat"),
    ("immobilisations_nettes", "Actif immobilisé net", "actif"),
    ("actif_circulant", "Actif circulant", "actif"),
    ("total_actif", "Total actif", "actif"),
    ("capitaux_propres", "Capitaux propres", "passif"),
    ("dettes_financieres", "Dettes financières", "passif"),
    ("passif_circulant", "Passif circulant", "passif"),
    ("total_dettes", "Total dettes", "passif"),
    ("total_passif", "Total passif", "passif"),
    ("bfr", "Besoin en fonds de roulement (BFR)", "tresorerie"),
    ("fonds_roulement", "Fonds de roulement net", "tresorerie"),
    ("tresorerie", "Trésorerie", "tresorerie"),
    ("tresorerie_nette", "Trésorerie nette", "tresorerie"),
]
