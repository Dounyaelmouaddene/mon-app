"""
RiskPilot - projection financière et analyse de scénarios.

Le moteur reconstruit un compte de résultat et un bilan projetés année après
année à partir d'hypothèses simples et explicites :

* croissance du chiffre d'affaires ;
* marge d'EBE cible (les « autres charges externes » absorbent l'écart, afin de
  garantir la cohérence des trois états) ;
* délais de rotation (DSO, DIO, DPO) pilotant le BFR ;
* investissements, taux d'intérêt de la dette, remboursement et distribution de
  dividendes.

Chaque exercice projeté est ensuite **repassé dans le moteur de notation**, ce
qui permet de suivre la trajectoire du score et de détecter une rupture de
trésorerie plusieurs exercices à l'avance.
"""

from __future__ import annotations

import math
from typing import Any, Optional

import pandas as pd

from . import config as cfg
from .ratios import clean_ratios, compute_aggregates, compute_ratios, num
from .scoring import compute_score

# Clés de la restitution annuelle
PROJECTION_COLUMNS = [
    "annee",
    "chiffre_affaires",
    "ebe",
    "resultat_net",
    "caf",
    "capex",
    "remboursement_dette",
    "dividendes",
    "variation_bfr",
    "tresorerie",
    "tresorerie_nette",
    "bfr",
    "capitaux_propres",
    "dettes_financieres",
    "total_actif",
    "passif_circulant",
]

DEFAULT_ASSUMPTIONS: dict[str, float] = {
    "croissance_ca": 0.03,
    "evolution_marge_ebe": 0.0,
    "variation_dso": 0.0,
    "variation_dio": 0.0,
    "variation_dpo": 0.0,
    "capex_pct_ca": 0.03,
    "taux_interet_dette": 0.06,
    "payout_dividendes": 0.20,
    "remboursement_dette": 0.15,
}


def _div(a: float, b: float, default: float = 0.0) -> float:
    if b in (0, None) or not math.isfinite(b):
        return default
    return a / b


def assumptions_from_scenario(name: str) -> dict[str, float]:
    """Hypothèses prédéfinies (Base / Pessimiste / Optimiste)."""
    preset = cfg.DEFAULT_SCENARIOS.get(name, cfg.DEFAULT_SCENARIOS["Base"])
    out = dict(DEFAULT_ASSUMPTIONS)
    for key, value in preset.items():
        if key in DEFAULT_ASSUMPTIONS:
            out[key] = float(value)
    return out


def project(
    data: dict,
    assumptions: Optional[dict] = None,
    horizon: int = 3,
) -> pd.DataFrame:
    """
    Projette les états financiers sur ``horizon`` exercices.

    Retourne un DataFrame dont la première ligne (``annee`` = exercice saisi)
    correspond à la situation actuelle, suivie des exercices projetés.
    """
    hyp = dict(DEFAULT_ASSUMPTIONS)
    hyp.update({k: v for k, v in (assumptions or {}).items() if k in DEFAULT_ASSUMPTIONS})

    base = compute_aggregates(data)
    ca0 = base["chiffre_affaires"]

    if ca0 <= 0:
        return pd.DataFrame(columns=PROJECTION_COLUMNS)

    annee0 = int(num(data.get("annee"), 2025.0))

    # --- ratios de structure de l'exercice de départ ------------------------ #
    ratio_achats = _div(base["achats_consommes"], ca0)
    ratio_personnel = _div(base["charges_personnel"], ca0)
    ratio_impots_taxes = _div(base["impots_taxes"], ca0)
    ratio_autres_actifs = _div(base["autres_actifs_circulants"], ca0)
    ratio_fisc_soc = _div(base["dettes_fiscales_sociales"], ca0)
    ratio_autres_passifs = _div(base["autres_passifs_circulants"], ca0)
    ratio_concours = _div(base["concours_bancaires"], ca0)
    marge_ebe0 = _div(base["ebe"], ca0)
    taux_amort = _div(base["dotations_amortissements"], max(base["immobilisations_nettes"], 1.0))
    taux_amort = min(max(taux_amort, 0.05), 0.40)
    taux_is = num(data.get("taux_is"), 0.20)
    if taux_is > 1:
        taux_is = taux_is / 100.0
    effectif = num(data.get("effectif"))

    dso0 = _div(base["creances_clients"], ca0) * 365.0
    dio0 = _div(base["stocks"], base["achats_consommes"]) * 365.0
    dpo0 = _div(base["dettes_fournisseurs"], base["achats_consommes"]) * 365.0

    # --- état initial ------------------------------------------------------- #
    etat: dict[str, float] = {
        "annee": annee0,
        "chiffre_affaires": ca0,
        "achats": base["achats_consommes"],
        "personnel": base["charges_personnel"],
        "externes": base["charges_externes"],
        "impots_taxes": base["impots_taxes"],
        "dotations": base["dotations_amortissements"],
        "charges_financieres": base["charges_financieres"],
        "ebe": base["ebe"],
        "resultat_exploitation": base["resultat_exploitation"],
        "resultat_net": base["resultat_net"],
        "caf": base["caf"],
        "capex": 0.0,
        "remboursement_dette": 0.0,
        "dividendes": 0.0,
        "variation_bfr": 0.0,
        "immo_net": base["immobilisations_nettes"],
        "stocks": base["stocks"],
        "clients": base["creances_clients"],
        "autres_actifs": base["autres_actifs_circulants"],
        "tresorerie": base["tresorerie"],
        "capital": base["capital_social"],
        "reserves": base["reserves_report"],
        "capitaux_propres": base["capitaux_propres"],
        "dettes_fin_lt": base["dettes_financieres_lt"],
        "concours": base["concours_bancaires"],
        "fournisseurs": base["dettes_fournisseurs"],
        "fiscales_sociales": base["dettes_fiscales_sociales"],
        "autres_passifs": base["autres_passifs_circulants"],
        "bfr": base["bfr"],
        "gap": 0.0,
        "dette_remboursee": 0.0,
    }

    lignes: list[dict] = []
    lignes.append(_ligne_from_etat(etat, data, dso0, prev_ca=None))

    # --- projection --------------------------------------------------------- #
    remboursement_annuel = hyp["remboursement_dette"] * base["dettes_financieres_lt"]

    for t in range(1, int(horizon) + 1):
        prev = etat
        ca = prev["chiffre_affaires"] * (1.0 + hyp["croissance_ca"])

        marge_ebe = marge_ebe0 + hyp["evolution_marge_ebe"]
        marge_ebe = min(max(marge_ebe, -1.5), 0.80)
        ebe = ca * marge_ebe

        achats = ca * ratio_achats
        personnel = ca * ratio_personnel
        impots_taxes = ca * ratio_impots_taxes
        # Les charges externes équilibrent la marge d'EBE cible.
        externes = ca - achats - personnel - impots_taxes - ebe

        capex = ca * hyp["capex_pct_ca"]
        dotations = taux_amort * max(prev["immo_net"], 0.0)
        immo_net = max(0.0, prev["immo_net"] + capex - dotations)

        # Dette financière à moyen/long terme : remboursement linéaire constant.
        remboursement = min(remboursement_annuel, prev["dettes_fin_lt"])
        dettes_fin_lt = max(0.0, prev["dettes_fin_lt"] - remboursement)
        # Les concours bancaires courants suivent l'activité.
        concours = ca * ratio_concours
        dettes_financieres = dettes_fin_lt + concours

        charges_financieres = hyp["taux_interet_dette"] * (
            (prev["dettes_fin_lt"] + prev["concours"]) + dettes_financieres
        ) / 2.0

        resultat_exploitation = ebe - dotations
        rai = resultat_exploitation - charges_financieres
        impot = max(0.0, rai) * taux_is
        resultat_net = rai - impot
        caf = resultat_net + dotations
        dividendes = hyp["payout_dividendes"] * max(0.0, resultat_net)

        # --- besoin en fonds de roulement ---------------------------------- #
        dso = max(0.0, dso0 + hyp["variation_dso"])
        dio = max(0.0, dio0 + hyp["variation_dio"])
        dpo = max(0.0, dpo0 + hyp["variation_dpo"])
        clients = ca * dso / 365.0
        stocks = achats * dio / 365.0
        fournisseurs = achats * dpo / 365.0
        autres_actifs = ca * ratio_autres_actifs
        fiscales_sociales = ca * ratio_fisc_soc
        autres_passifs = ca * ratio_autres_passifs

        bfr = (stocks + clients + autres_actifs) - (fournisseurs + fiscales_sociales + autres_passifs)
        variation_bfr = bfr - prev["bfr"]
        variation_concours = concours - prev["concours"]

        tresorerie = (prev["tresorerie"] + caf - variation_bfr - capex
                      - remboursement - dividendes + variation_concours)

        gap = max(0.0, -tresorerie)  # besoin de financement à couvrir

        capital = prev["capital"]
        capitaux_propres = prev["capitaux_propres"] + resultat_net - dividendes
        reserves = capitaux_propres - capital - resultat_net

        etat = {
            "annee": annee0 + t,
            "chiffre_affaires": ca,
            "achats": achats,
            "personnel": personnel,
            "externes": externes,
            "impots_taxes": impots_taxes,
            "dotations": dotations,
            "charges_financieres": charges_financieres,
            "ebe": ebe,
            "resultat_exploitation": resultat_exploitation,
            "resultat_net": resultat_net,
            "caf": caf,
            "capex": capex,
            "remboursement_dette": remboursement,
            "dividendes": dividendes,
            "variation_bfr": variation_bfr,
            "immo_net": immo_net,
            "stocks": stocks,
            "clients": clients,
            "autres_actifs": autres_actifs,
            "tresorerie": tresorerie,
            "capital": capital,
            "reserves": reserves,
            "capitaux_propres": capitaux_propres,
            "dettes_fin_lt": dettes_fin_lt,
            "concours": concours,
            "fournisseurs": fournisseurs,
            "fiscales_sociales": fiscales_sociales,
            "autres_passifs": autres_passifs,
            "bfr": bfr,
            "gap": gap,
            "dette_remboursee": remboursement,
        }
        lignes.append(_ligne_from_etat(etat, data, dso0, prev_ca=prev["chiffre_affaires"]))

    return pd.DataFrame(lignes)


def _ligne_from_etat(
    etat: dict[str, float],
    base_data: dict,
    dso0: float,
    prev_ca: Optional[float],
) -> dict:
    """
    Reconstruit la ligne projetée : agrégats, ratios et score, en repassant par
    le moteur de notation (aucune formule de score n'est dupliquée ici).
    """
    # Reconstruit une saisie au format "schéma utilisateur" pour réutiliser le
    # même moteur de ratios et de notation que l'analyse du présent.
    data = dict(base_data)
    data.update({
        "chiffre_affaires": etat["chiffre_affaires"],
        "achats_consommes": etat["achats"],
        "charges_personnel": etat["personnel"],
        "charges_externes": etat["externes"],
        "impots_taxes": etat["impots_taxes"],
        "dotations_amortissements": etat["dotations"],
        "charges_financieres": etat["charges_financieres"],
        "immobilisations_nettes": etat["immo_net"],
        "stocks": etat["stocks"],
        "creances_clients": etat["clients"],
        "autres_actifs_circulants": etat["autres_actifs"],
        "tresorerie": etat["tresorerie"],
        "capital_social": etat["capital"],
        "reserves_report": etat["reserves"],
        "dettes_financieres_lt": etat["dettes_fin_lt"],
        "concours_bancaires": etat["concours"],
        "dettes_fournisseurs": etat["fournisseurs"],
        "dettes_fiscales_sociales": etat["fiscales_sociales"],
        "autres_passifs_circulants": etat["autres_passifs"],
        "prev_ca": prev_ca if prev_ca is not None else base_data.get("prev_ca", 0.0),
        "annee": etat["annee"],
    })

    agg = compute_aggregates(data)
    ratios = compute_ratios(data, prev_ca=data["prev_ca"])
    result = compute_score(data, ratios=ratios)

    return {
        "annee": etat["annee"],
        "chiffre_affaires": etat["chiffre_affaires"],
        "ebe": etat["ebe"],
        "resultat_net": etat["resultat_net"],
        "caf": etat["caf"],
        "capex": etat["capex"],
        "remboursement_dette": etat["remboursement_dette"],
        "dividendes": etat["dividendes"],
        "variation_bfr": etat["variation_bfr"],
        "tresorerie": etat["tresorerie"],
        "tresorerie_nette": etat["tresorerie"] - etat["concours"],
        "bfr": etat["bfr"],
        "capitaux_propres": etat["capitaux_propres"],
        "dettes_financieres": etat["dettes_fin_lt"] + etat["concours"],
        "total_actif": agg["total_actif"],
        "passif_circulant": agg["passif_circulant"],
        "actif_circulant": agg["actif_circulant"],
        "dso": ratios.get("dso"),
        "dio": ratios.get("dio"),
        "dpo": ratios.get("dpo"),
        "liquidite_generale": ratios.get("liquidite_generale"),
        "autonomie_financiere": ratios.get("autonomie_financiere"),
        "capacite_remboursement": ratios.get("capacite_remboursement"),
        "marge_ebe": ratios.get("marge_ebe"),
        "marge_nette": ratios.get("marge_nette"),
        "score": result.score,
        "classe": result.grade,
        "pd_expert": result.pd_expert,
        "gap_tresorerie": etat["gap"],
        "dso_hypothese": dso0,
        # ratios et notes conservés pour les graphiques et le suivi par exercice
        "ratios": clean_ratios(ratios),
        "ratio_scores": result.ratio_scores,
    }


def first_breach_year(df: pd.DataFrame) -> Optional[dict]:
    """
    Détecte le premier exercice où la situation se dégrade nettement :
    trésorerie négative, ou score passant sous 50, ou capitaux propres négatifs.
    """
    if df is None or df.empty:
        return None
    for _, row in df.iloc[1:].iterrows():
        if (num(row.get("tresorerie")) < 0
                or num(row.get("score")) < 50
                or num(row.get("capitaux_propres")) < 0):
            return {
                "annee": int(row["annee"]),
                "tresorerie": float(num(row.get("tresorerie"))),
                "score": float(num(row.get("score"))),
                "capitaux_propres": float(num(row.get("capitaux_propres"))),
                "gap": float(num(row.get("gap_tresorerie"))),
            }
    return None


def compare_scenarios(data: dict, horizon: int = 3, custom: Optional[dict] = None) -> dict[str, pd.DataFrame]:
    """Projette les trois scénarios prédéfinis (et un scénario personnalisé)."""
    out: dict[str, pd.DataFrame] = {}
    for name in cfg.DEFAULT_SCENARIOS:
        out[name] = project(data, assumptions_from_scenario(name), horizon=horizon)
    if custom:
        out["Personnalisé"] = project(data, assumptions=custom, horizon=horizon)
    return out
