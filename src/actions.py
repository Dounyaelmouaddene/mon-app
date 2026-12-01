"""
RiskPilot - moteur de recommandations et plan d'actions préventives.

Le module traduit les faiblesses détectées (ratios hors norme, alertes,
signaux faibles) en **actions préventives hiérarchisées**, chiffrées en gain de
score, en trésorerie ou en résultat, avec un horizon de mise en œuvre et un
responsable suggéré.

Chaque action est reliée à un ratio cible : l'impact sur le score est estimé en
rejouant le moteur de notation avec ce ratio corrigé, ce qui garantit la
cohérence entre le diagnostic et le plan d'action.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import pandas as pd

from . import config as cfg
from .ratios import is_number, num, sdiv
from .scoring import ScoreResult, compute_score

PRIORITIES: dict[int, dict] = {
    1: {"label": "🔴 Immédiate", "horizon": "0 à 1 mois", "rank": 1},
    2: {"label": "🟠 Courte échéance", "horizon": "1 à 3 mois", "rank": 2},
    3: {"label": "🟡 Moyenne échéance", "horizon": "3 à 6 mois", "rank": 3},
    4: {"label": "🟢 Action structurelle", "horizon": "6 à 18 mois", "rank": 4},
}


@dataclass
class Action:
    code: str
    priorite: int
    theme: str
    titre: str
    description: str
    declencheur: str
    cible: str = ""
    suivi: str = ""
    responsable: str = "Direction générale"
    effort: str = "Moyen"
    ratio_cible: Optional[str] = None
    nouvelle_valeur: Optional[float] = None
    impact_cash: Optional[float] = None
    impact_resultat: Optional[float] = None
    tags: list[str] = field(default_factory=list)


@dataclass
class PlanContext:
    data: dict
    ratios: dict
    metrics: dict
    result: ScoreResult
    benchmark: dict[str, float] = field(default_factory=dict)

    def ratio(self, key: str) -> Optional[float]:
        value = self.ratios.get(key)
        return float(value) if is_number(value) else None

    def metric(self, key: str) -> Optional[float]:
        value = self.metrics.get(key)
        return float(value) if is_number(value) else None

    @property
    def ca(self) -> float:
        return num(self.metrics.get("chiffre_affaires"))

    @property
    def achats(self) -> float:
        return num(self.metrics.get("achats_consommes"))


# --------------------------------------------------------------------------- #
# Règles de détection
# --------------------------------------------------------------------------- #

RULES: list[Callable[[PlanContext], Optional[Action]]] = []


def rule(fn: Callable[[PlanContext], Optional[Action]]):
    RULES.append(fn)
    return fn


# ---------------------------------------------------------------- trésorerie #
@rule
def r_tresorerie_critique(ctx: PlanContext) -> Optional[Action]:
    jours = ctx.ratio("tresorerie_jours_ca")
    if jours is None or jours >= 10:
        return None
    return Action(
        code="TRES-01",
        priorite=1,
        theme="Trésorerie",
        titre="Sécuriser immédiatement la trésorerie d'exploitation",
        description=(
            "La trésorerie ne couvre même pas 10 jours de chiffre d'affaires. "
            "Mettre en place un plan de trésorerie glissant à 13 semaines, "
            "recenser les encaissements clients attendus semaine par semaine, "
            "caler les décaissements non critiques et négocier avec la banque "
            "une ligne de crédit de campagne ou une autorisation de découvert "
            "dimensionnée sur le pic de besoin identifié."
        ),
        declencheur=f"Trésorerie = {jours:.0f} jours de CA (seuil d'alerte : 10 jours)",
        cible="Trésorerie ≥ 30 jours de CA",
        suivi="Trésorerie disponible journalière, écart au plan glissant",
        responsable="Direction financière",
        effort="Moyen",
        ratio_cible="tresorerie_jours_ca",
        nouvelle_valeur=30.0,
        tags=["Urgence", "Banque"],
    )


@rule
def r_tresorerie_faible(ctx: PlanContext) -> Optional[Action]:
    jours = ctx.ratio("tresorerie_jours_ca")
    if jours is None or not (10 <= jours < 20):
        return None
    return Action(
        code="TRES-02",
        priorite=2,
        theme="Trésorerie",
        titre="Renforcer le coussin de trésorerie",
        description=(
            "La trésorerie reste inférieure à 20 jours de CA, sans marge de "
            "sécurité en cas d'impayé. Accélérer les encaissements (relances "
            "systématiques, prélèvement automatique), provoquer un point banque "
            "et constituer une réserve équivalente à un mois de charges fixes."
        ),
        declencheur=f"Trésorerie = {jours:.0f} jours de CA",
        cible="Trésorerie ≥ 30 jours de CA",
        suivi="Solde de trésorerie, DSO",
        responsable="Direction financière",
        effort="Faible",
        ratio_cible="tresorerie_jours_ca",
        nouvelle_valeur=30.0,
        tags=["Trésorerie"],
    )


@rule
def r_liquidite(ctx: PlanContext) -> Optional[Action]:
    liq = ctx.ratio("liquidite_generale")
    if liq is None or liq >= 1.2:
        return None
    return Action(
        code="LIQ-01",
        priorite=1 if liq < 1.0 else 2,
        theme="Liquidité",
        titre="Rétablir l'équilibre entre actif et passif circulants",
        description=(
            "L'actif circulant ne couvre plus le passif circulant : le cycle "
            "d'exploitation se finance par les concours bancaires. Actions : "
            "réduire les stocks dormants, céder ou sortir les créances les plus "
            "anciennes, obtenir un rééchelonnement des dettes fournisseurs et "
            "fiscales, et transformer une partie du découvert en crédit à moyen "
            "terme amortissable."
        ),
        declencheur=f"Liquidité générale = {liq:.2f} (seuil sain : 1,2)",
        cible="Liquidité générale ≥ 1,5",
        suivi="Liquidité générale, BFR en jours de CA",
        responsable="Direction financière",
        effort="Élevé",
        ratio_cible="liquidite_generale",
        nouvelle_valeur=max(1.5, liq + 0.3),
        tags=["BFR", "Banque"],
    )


@rule
def r_bfr(ctx: PlanContext) -> Optional[Action]:
    bfr = ctx.ratio("bfr_jours_ca")
    if bfr is None or bfr <= 90:
        return None
    besoin = ctx.ca * (bfr - 75.0) / 365.0
    return Action(
        code="BFR-01",
        priorite=2,
        theme="Besoin en fonds de roulement",
        titre="Réduire le BFR de 75 jours de CA",
        description=(
            "Le BFR immobilise plus de trois mois de chiffre d'affaires. Mettre "
            "en place un comité hebdomadaire clients/stocks/fournisseurs piloté "
            "par trois indicateurs (DSO, DIO, DPO) avec objectifs par service."
        ),
        declencheur=f"BFR = {bfr:.0f} jours de CA (seuil d'alerte : 90 jours)",
        cible="BFR ≤ 75 jours de CA",
        suivi="DSO, DIO, DPO, BFR en jours de CA",
        responsable="Direction financière",
        effort="Moyen",
        ratio_cible="bfr_jours_ca",
        nouvelle_valeur=75.0,
        impact_cash=besoin,
        tags=["BFR"],
    )


# ------------------------------------------------------------------ clients #
@rule
def r_dso(ctx: PlanContext) -> Optional[Action]:
    dso = ctx.ratio("dso")
    if dso is None or dso <= 60:
        return None
    cible = 45.0 if dso > 75 else 55.0
    cash = ctx.ca * (dso - cible) / 365.0
    return Action(
        code="CLI-01",
        priorite=1 if dso > 90 else 2,
        theme="Créances clients",
        titre="Réduire le délai de règlement clients",
        description=(
            f"Le DSO atteint {dso:.0f} jours. Mesures : relances automatisées à "
            "J+1 de l'échéance, escalade au dirigeant dès 15 jours de retard, "
            "gel des livraisons au-delà de deux échéances impayées, incitation "
            "à l'escompte pour paiement comptant, et négociation d'un contrat "
            "d'affacturage sur le poste clients le plus ancien. Vérifier aussi "
            "la qualité du débiteur (assurance-crédit) avant toute nouvelle "
            "commande importante."
        ),
        declencheur=f"DSO = {dso:.0f} jours (seuil : 60 jours)",
        cible=f"DSO ≤ {cible:.0f} jours",
        suivi="DSO, balance âgée des créances, taux d'impayés",
        responsable="Direction commerciale et financière",
        effort="Moyen",
        ratio_cible="dso",
        nouvelle_valeur=cible,
        impact_cash=cash,
        tags=["Clients", "Cash"],
    )


@rule
def r_concentration_client(ctx: PlanContext) -> Optional[Action]:
    part = num(ctx.data.get("part_top_client"))
    if part < 0.30:
        return None
    return Action(
        code="CLI-02",
        priorite=2 if part < 0.50 else 1,
        theme="Dépendance commerciale",
        titre="Réduire la dépendance au principal client",
        description=(
            f"Le premier client représente {part:.0%} du chiffre d'affaires : "
            "la perte de ce contrat suffirait à mettre l'entreprise en "
            "difficulté. Objectif : ramener cette part sous 25 % en 18 mois via "
            "la prospection de nouveaux segments, la diversification de "
            "l'offre et, le cas échéant, l'extension géographique. Sécuriser "
            "en parallèle le contrat existant (engagement de volume, clauses "
            "de révision de prix)."
        ),
        declencheur=f"Poids du 1er client = {part:.0%} du CA",
        cible="Poids du 1er client < 25 %",
        suivi="Part du top 1 et top 5 clients dans le CA",
        responsable="Direction générale et commerciale",
        effort="Élevé",
        tags=["Commercial", "Diversification"],
    )


# ------------------------------------------------------------------ stocks #
@rule
def r_stocks(ctx: PlanContext) -> Optional[Action]:
    dio = ctx.ratio("dio")
    if dio is None or dio <= 90:
        return None
    cible = 60.0
    cash = ctx.achats * (dio - cible) / 365.0
    return Action(
        code="STO-01",
        priorite=2 if dio < 140 else 1,
        theme="Stocks",
        titre="Déstocker et assainir les approvisionnements",
        description=(
            f"Les stocks représentent {dio:.0f} jours d'achats. Identifier les "
            "articles à rotation lente et sans perspective (dépréciation, "
            "destruction, vente au rabais), plafonner les références, aligner "
            "les commandes sur les prévisions de vente et mettre en place des "
            "indicateurs de couverture par famille de produits."
        ),
        declencheur=f"Durée d'écoulement des stocks = {dio:.0f} jours (seuil : 90 j)",
        cible=f"Durée d'écoulement ≤ {cible:.0f} jours",
        suivi="DIO, taux de rotation, valeur des stocks dormants",
        responsable="Direction des opérations",
        effort="Moyen",
        ratio_cible="dio",
        nouvelle_valeur=cible,
        impact_cash=cash,
        tags=["Stocks", "Cash"],
    )


# ------------------------------------------------------------- fournisseurs #
@rule
def r_dpo(ctx: PlanContext) -> Optional[Action]:
    dpo = ctx.ratio("dpo")
    if dpo is None or dpo >= 30:
        return None
    cash = ctx.achats * (45.0 - dpo) / 365.0
    return Action(
        code="FOU-01",
        priorite=2,
        theme="Fournisseurs",
        titre="Négocier des délais de paiement fournisseurs",
        description=(
            f"Le délai fournisseurs n'est que de {dpo:.0f} jours, ce qui "
            "finance l'exploitation à crédit court. Négocier un passage à "
            "45-60 jours sur les fournisseurs stratégiques en échange d'un "
            "volume ou d'un engagement d'achat, et formaliser les échéanciers "
            "par écrit pour éviter les ruptures d'approvisionnement."
        ),
        declencheur=f"DPO = {dpo:.0f} jours (repère : 45 à 60 jours)",
        cible="DPO ≥ 45 jours",
        suivi="DPO, respect des échéanciers négociés",
        responsable="Direction des achats",
        effort="Moyen",
        ratio_cible="dpo",
        nouvelle_valeur=45.0,
        impact_cash=cash,
        tags=["Fournisseurs", "Cash"],
    )


@rule
def r_retard_fournisseurs(ctx: PlanContext) -> Optional[Action]:
    retard = num(ctx.data.get("retard_fournisseurs_jours"))
    if retard < 30:
        return None
    return Action(
        code="FOU-02",
        priorite=1 if retard >= 60 else 2,
        theme="Fournisseurs",
        titre="Traiter les retards de paiement fournisseurs",
        description=(
            f"Les paiements fournisseurs accusent en moyenne {retard:.0f} jours "
            "de retard : risque de rupture d'approvisionnement, de blocage de "
            "compte fournisseur et de contentieux. Cadrer chaque fournisseur "
            "critique avec un échéancier écrit, prioriser les payables dans le "
            "plan de trésorerie et informer en amont pour préserver la relation."
        ),
        declencheur=f"Retard moyen fournisseurs = {retard:.0f} jours",
        cible="Retard moyen < 15 jours",
        suivi="Retard moyen par fournisseur, incidents de commande",
        responsable="Direction financière et achats",
        effort="Moyen",
        tags=["Fournisseurs", "Risque juridique"],
    )


# -------------------------------------------------------------- rentabilité #
@rule
def r_ebe_negatif(ctx: PlanContext) -> Optional[Action]:
    marge = ctx.ratio("marge_ebe")
    if marge is None or marge >= 0:
        return None
    return Action(
        code="REN-01",
        priorite=1,
        theme="Rentabilité",
        titre="Redresser l'exploitation : l'EBE est négatif",
        description=(
            "L'activité ne couvre pas ses charges d'exploitation décaissées : "
            "chaque vente détruit de la trésorerie. Sous 3 mois : segmentation "
            "de l'offre par contribution, arrêt des productions déficitaires, "
            "hausse ciblée des prix, renégociation des achats et "
            "réorganisation des charges de structure. Élaborer en parallèle un "
            "budget de trésorerie de sauvetage et, si nécessaire, saisir le "
            "médiateur du crédit ou solliciter un mandat ad hoc."
        ),
        declencheur=f"Marge d'EBE = {marge:.1%} (négative)",
        cible="Marge d'EBE ≥ 5 %",
        suivi="Marge d'EBE, point mort mensuel, contribution par gamme",
        responsable="Direction générale",
        effort="Élevé",
        ratio_cible="marge_ebe",
        nouvelle_valeur=0.05,
        tags=["Urgence", "Rentabilité"],
    )


@rule
def r_marge_faible(ctx: PlanContext) -> Optional[Action]:
    marge = ctx.ratio("marge_ebe")
    if marge is None or not (0 <= marge < 0.05):
        return None
    gain = ctx.ca * (0.08 - marge)
    return Action(
        code="REN-02",
        priorite=2,
        theme="Rentabilité",
        titre="Améliorer la marge d'exploitation",
        description=(
            f"La marge d'EBE ({marge:.1%}) est inférieure au seuil de solidité "
            "de 8 % : la capacité d'autofinancement reste fragile. Revue de "
            "prix (élasticité, remises commerciales excessives), chasse aux "
            "coûts non créateurs de valeur, réinternalisation/externalisation "
            "des activités non rentables, et arbitrage du mix produits."
        ),
        declencheur=f"Marge d'EBE = {marge:.1%} (seuil : 8 %)",
        cible="Marge d'EBE ≥ 8 %",
        suivi="Marge d'EBE, marge brute par gamme, taux de remise moyen",
        responsable="Direction générale et commerciale",
        effort="Moyen",
        ratio_cible="marge_ebe",
        nouvelle_valeur=0.08,
        impact_resultat=gain,
        tags=["Rentabilité"],
    )


@rule
def r_resultat_net_negatif(ctx: PlanContext) -> Optional[Action]:
    rn = ctx.metric("resultat_net")
    if rn is None or rn >= 0:
        return None
    return Action(
        code="REN-03",
        priorite=1,
        theme="Résultat",
        titre="Ramener le résultat net à l'équilibre",
        description=(
            "Le résultat net est déficitaire. Analyse à conduire par étage : "
            "marge d'exploitation, poids des amortissements (actifs "
            "surdimensionnés), et surtout charges financières liées au niveau "
            "d'endettement. Toute amélioration durable passe par la "
            "combinaison d'un plan de marge et d'un allègement de la dette."
        ),
        declencheur=f"Résultat net = {rn:,.0f}",
        cible="Résultat net positif",
        suivi="Résultat net, marge nette, ROE",
        responsable="Direction générale",
        effort="Élevé",
        tags=["Résultat"],
    )


# ---------------------------------------------------------------- structure #
@rule
def r_capitaux_propres_negatifs(ctx: PlanContext) -> Optional[Action]:
    cp = ctx.metric("capitaux_propres")
    capital = ctx.metric("capital_social")
    if cp is None or cp >= 0:
        return None
    seuil = (capital or 0.0) / 2.0
    return Action(
        code="STR-00",
        priorite=1,
        theme="Structure",
        titre="Capitaux propres négatifs : régulariser sans délai",
        description=(
            "Les capitaux propres sont inférieurs à la moitié du capital "
            "social. En droit des sociétés (art. L223-42 pour la SARL, "
            "art. L225-248 pour la SA), l'assemblée doit être consultée dans "
            "les 4 mois suivant l'approbation des comptes et statuer sur la "
            "poursuite de l'activité. Il est impératif de reconstituer les "
            "fonds propres (augmentation de capital, abandon de créances des "
            "associés, subvention d'établissement) ou de préparer une "
            "procédure de prévention (mandat ad hoc, conciliation) afin "
            "d'éviter une action en comblement du passif."
        ),
        declencheur="Capitaux propres négatifs (capitaux propres < capital social)",
        cible="Capitaux propres ≥ 50 % du capital social",
        suivi="Capitaux propres, décisions de l'assemblée générale",
        responsable="Associés et direction générale",
        effort="Élevé",
        tags=["Urgence", "Juridique"],
    )


@rule
def r_capitaux_propres_insuffisants(ctx: PlanContext) -> Optional[Action]:
    cp = ctx.metric("capitaux_propres")
    capital = ctx.metric("capital_social")
    if cp is None or cp < 0 or capital is None or capital <= 0:
        return None
    if cp >= capital / 2.0:
        return None
    return Action(
        code="STR-01",
        priorite=1,
        theme="Structure",
        titre="Reconstituer le capital (perte de plus de la moitié)",
        description=(
            "Les capitaux propres sont descendus sous la moitié du capital "
            "social : l'obligation d'information de l'assemblée des associés "
            "s'applique et la continuité d'exploitation doit être justifiée. "
            "Prévoir une recapitalisation ou un abandon de créances, et "
            "présenter une trajectoire de retour à l'équilibre crédible."
        ),
        declencheur=f"Capitaux propres = {cp:,.0f} < 50 % du capital ({capital / 2:,.0f})",
        cible="Capitaux propres ≥ 50 % du capital social",
        suivi="Capitaux propres, situation nette",
        responsable="Associés et direction générale",
        effort="Élevé",
        tags=["Urgence", "Juridique"],
    )


@rule
def r_autonomie(ctx: PlanContext) -> Optional[Action]:
    auto = ctx.ratio("autonomie_financiere")
    if auto is None or auto >= 0.20:
        return None
    return Action(
        code="STR-02",
        priorite=1 if auto < 0.10 else 2,
        theme="Structure",
        titre="Renforcer les fonds propres",
        description=(
            f"L'autonomie financière est de {auto:.0%} : les capitaux propres "
            "ne financent qu'une part marginale du bilan, ce qui rend "
            "l'entreprise dépendante de ses créanciers. Leviers : "
            "augmentation de capital ou apports en compte courant bloqué "
            "(quasi-fonds propres), abandon de créances avec clause de retour "
            "à meilleure fortune, cession d'actifs non stratégiques, et "
            "étalement des distributions aux associés."
        ),
        declencheur=f"Autonomie financière = {auto:.0%} (seuil : 20 %)",
        cible="Autonomie financière ≥ 30 %",
        suivi="Autonomie financière, gearing",
        responsable="Associés et direction générale",
        effort="Élevé",
        ratio_cible="autonomie_financiere",
        nouvelle_valeur=0.30,
        tags=["Structure", "Fonds propres"],
    )


@rule
def r_capacite_remboursement(ctx: PlanContext) -> Optional[Action]:
    cr = ctx.ratio("capacite_remboursement")
    if cr is None or cr <= 3.0:
        return None
    return Action(
        code="STR-03",
        priorite=1 if cr > 5.0 else 2,
        theme="Endettement",
        titre="Alléger ou rééchelonner la dette financière",
        description=(
            f"La dette financière représente {cr:.1f} années d'EBE : le service "
            "de la dette pèse sur la trésorerie et fragilise la structure. "
            "Négocier auprès de la banque un rééchelonnement (allongement de "
            "la maturité, différé d'amortissement), un refinancement à "
            "meilleur taux, ou la consolidation des concours courants en "
            "crédit à moyen terme. Étudier en parallèle un remboursement "
            "anticipé par cession d'actifs."
        ),
        declencheur=f"Capacité de remboursement = {cr:.1f} ans d'EBE (seuil : 3 ans)",
        cible="Capacité de remboursement ≤ 3 ans d'EBE",
        suivi="Encours de dette, ratio dette/EBE, échéancier bancaire",
        responsable="Direction financière",
        effort="Moyen",
        ratio_cible="capacite_remboursement",
        nouvelle_valeur=2.5,
        tags=["Banque", "Endettement"],
    )


@rule
def r_levier(ctx: PlanContext) -> Optional[Action]:
    levier = ctx.ratio("levier_dettes_fin_cp")
    if levier is None or levier <= 2.0:
        return None
    return Action(
        code="STR-04",
        priorite=2,
        theme="Endettement",
        titre="Réduire le gearing (dette financière / fonds propres)",
        description=(
            f"Le gearing atteint {levier:.1f}x les capitaux propres. Au-delà de "
            "2x, la capacité de rebond en cas de choc (baisse d'activité, "
            "retard de paiement majeur) devient très faible. Prioriser "
            "l'autofinancement du désendettement : plafonner les "
            "investissements à la stricte maintenance et affecter l'excédent "
            "de trésorerie au remboursement des dettes les plus coûteuses."
        ),
        declencheur=f"Levier = {levier:.1f}x (seuil : 2,0x)",
        cible="Levier ≤ 1,5x",
        suivi="Gearing, encours bancaire, valeur ajoutée par unité de dette",
        responsable="Direction financière",
        effort="Moyen",
        ratio_cible="levier_dettes_fin_cp",
        nouvelle_valeur=1.5,
        tags=["Endettement"],
    )


@rule
def r_cycle_conversion(ctx: PlanContext) -> Optional[Action]:
    cyc = ctx.ratio("cycle_conversion")
    if cyc is None or cyc <= 90:
        return None
    cash = ctx.ca * (cyc - 75.0) / 365.0
    return Action(
        code="BFR-02",
        priorite=2,
        theme="Besoin en fonds de roulement",
        titre="Raccourcir le cycle de conversion de trésorerie",
        description=(
            f"Le cycle de conversion atteint {cyc:.0f} jours : chaque jour "
            "supplémentaire doit être financé par la trésorerie ou la dette "
            "courte. Prioriser les trois leviers dans cet ordre : encaissement "
            "clients (le plus rapide), rotation des stocks, délais "
            "fournisseurs. Fixer un objectif chiffré par levier et le revoir "
            "chaque mois."
        ),
        declencheur=f"Cycle de conversion = {cyc:.0f} jours (seuil : 90 jours)",
        cible="Cycle de conversion ≤ 75 jours",
        suivi="DSO + DIO − DPO",
        responsable="Direction financière et opérations",
        effort="Moyen",
        ratio_cible="cycle_conversion",
        nouvelle_valeur=75.0,
        impact_cash=cash,
        tags=["BFR", "Cash"],
    )


# ---------------------------------------------------------------- croissance #
@rule
def r_croissance_negative(ctx: PlanContext) -> Optional[Action]:
    growth = ctx.ratio("croissance_ca")
    if growth is None or growth >= -0.10:
        return None
    return Action(
        code="CRO-01",
        priorite=1,
        theme="Activité",
        titre="Stopper l'érosion du chiffre d'affaires",
        description=(
            f"Le chiffre d'affaires recule de {abs(growth):.0%}. Identifier "
            "précisément l'origine (perte de client, pression tarifaire, "
            "rupture d'approvisionnement, dépendance à un marché en déclin) "
            "puis activer un plan commercial : relance du portefeuille "
            "existant, offres de rebond auprès des clients dormants, "
            "ajustement immédiat des charges variables et gel des "
            "recrutements non critiques."
        ),
        declencheur=f"Croissance du CA = {growth:.1%}",
        cible="Croissance du CA ≥ 0 %",
        suivi="CA mensuel, carnet de commandes, taux de reprise des devis",
        responsable="Direction commerciale",
        effort="Élevé",
        ratio_cible="croissance_ca",
        nouvelle_valeur=0.02,
        tags=["Commercial"],
    )


# ------------------------------------------------------------ signaux faibles #
@rule
def r_incidents_bancaires(ctx: PlanContext) -> Optional[Action]:
    if not ctx.data.get("sig_incidents_bancaires"):
        return None
    return Action(
        code="SIG-01",
        priorite=1,
        theme="Signaux faibles",
        titre="Régulariser la situation bancaire (incidents de paiement)",
        description=(
            "Des incidents de paiement ont été enregistrés dans les douze "
            "derniers mois. Ils dégradent la cotation bancaire et peuvent "
            "entraîner la résiliation des concours. Régulariser immédiatement "
            "les incidents, communiquer avec la banque sur un plan daté, "
            "anticiper les prélèvements importants (calendrier de trésorerie) "
            "et envisager une médiation du crédit si la relation se bloque."
        ),
        declencheur="Incidents bancaires ou impayés déclarés",
        cible="Aucun incident de paiement",
        suivi="Nombre d'incidents, cotation Banque de France / centrale des risques",
        responsable="Direction financière",
        effort="Faible",
        tags=["Urgence", "Banque"],
    )


@rule
def r_retards_salaires(ctx: PlanContext) -> Optional[Action]:
    if not ctx.data.get("sig_retards_salaires"):
        return None
    return Action(
        code="SIG-02",
        priorite=1,
        theme="Signaux faibles",
        titre="Traiter immédiatement les retards de salaires ou de cotisations",
        description=(
            "Des retards de salaires ou de cotisations sociales sont constatés. "
            "Le risque est triple : social (conflit, départs), juridique "
            "(pénal, action en redressement judiciaire sur assignation) et "
            "financier (majorations de retard, perte de confiance des "
            "partenaires). Sécuriser en priorité un financement de court terme, "
            "négocier un échéancier avec l'organisme social et communiquer "
            "transparemment auprès des équipes."
        ),
        declencheur="Retards de paiement des salaires ou cotisations déclarés",
        cible="Paiement des salaires et cotisations à échéance",
        suivi="Échéancier social, taux de paiement des cotisations",
        responsable="Direction générale et DRH",
        effort="Élevé",
        tags=["Urgence", "Social"],
    )


@rule
def r_dettes_fiscales(ctx: PlanContext) -> Optional[Action]:
    if not ctx.data.get("sig_dettes_fiscales_impayees"):
        return None
    return Action(
        code="SIG-03",
        priorite=1,
        theme="Signaux faibles",
        titre="Négocier un échéancier fiscal et social",
        description=(
            "Des dettes fiscales ou sociales échues restent impayées : c'est un "
            "critère d'ouverture de procédure collective sur assignation du "
            "créancier. Déposer rapidement une demande de délai de paiement "
            "(SIE / organisme social), proposer un échéancier soutenable adossé "
            "au plan de trésorerie, et consulter un conseil spécialisé pour "
            "envisager une commission des chefs de services financiers."
        ),
        declencheur="Dettes fiscales ou sociales échues non payées",
        cible="Dettes fiscales et sociales à jour ou échéancier accordé",
        suivi="Encours d'échéancier, respect des prélèvements",
        responsable="Direction financière",
        effort="Moyen",
        tags=["Urgence", "Fiscal"],
    )


@rule
def r_audit(ctx: PlanContext) -> Optional[Action]:
    if not ctx.data.get("sig_audit_reserves"):
        return None
    return Action(
        code="SIG-04",
        priorite=2,
        theme="Pilotage",
        titre="Traiter les réserves sur les comptes et la continuité d'exploitation",
        description=(
            "Le commissaire aux comptes a émis des réserves ou refuse de "
            "certifier les comptes, notamment sur la continuité "
            "d'exploitation. Constituer un dossier de justification : budget "
            "de trésorerie à 12 mois, accords de financement obtenus, "
            "prévisions validées. Associer l'auditeur à la construction du "
            "plan de redressement pour rétablir la confiance."
        ),
        declencheur="Réserves ou refus de certification déclarés",
        cible="Comptes certifiés sans réserve sur la continuité",
        suivi="Rapport de l'auditeur, plan de trésorerie 12 mois",
        responsable="Direction générale",
        effort="Moyen",
        tags=["Gouvernance"],
    )


@rule
def r_pertes_recurrentes(ctx: PlanContext) -> Optional[Action]:
    if not ctx.data.get("sig_pertes_recurrentes"):
        return None
    return Action(
        code="SIG-05",
        priorite=1,
        theme="Signaux faibles",
        titre="Enrayer les pertes récurrentes",
        description=(
            "L'entreprise a enregistré des pertes sur au moins deux exercices "
            "consécutifs : la dégradation est structurelle. Il est nécessaire "
            "de conduire un diagnostic global (offre, pricing, structure de "
            "coûts, financement) et de décider explicitement des "
            "renoncements : arrêt d'activités déficitaires, cession d'actifs, "
            "réduction du périmètre. Évaluer également les dispositifs de "
            "prévention amiable (mandat ad hoc, conciliation) avant toute "
            "cessation des paiements."
        ),
        declencheur="Pertes sur au moins deux exercices consécutifs",
        cible="Retour à un résultat net positif",
        suivi="Résultat net, plan d'économies réalisé / prévu",
        responsable="Direction générale",
        effort="Élevé",
        tags=["Urgence", "Restructuration"],
    )


@rule
def r_perte_client(ctx: PlanContext) -> Optional[Action]:
    if not ctx.data.get("sig_perte_client_majeur"):
        return None
    return Action(
        code="SIG-06",
        priorite=1,
        theme="Signaux faibles",
        titre="Compenser la perte d'un client majeur",
        description=(
            "La perte récente d'un client ou d'un marché significatif pèse sur "
            "l'activité future. Réviser immédiatement les prévisions de "
            "trésorerie en intégrant le manque à gagner, réduire les charges "
            "variables correspondantes et mobiliser un plan de reconquête "
            "(réaffectation des commerciaux, offres de substitution, "
            "partenariats)."
        ),
        declencheur="Perte d'un client ou marché significatif déclarée",
        cible="Chiffre d'affaires reconstitué à 12 mois",
        suivi="Carnet de commandes, taux de reconquête",
        responsable="Direction commerciale",
        effort="Élevé",
        tags=["Commercial"],
    )


@rule
def r_gouvernance(ctx: PlanContext) -> Optional[Action]:
    if not ctx.data.get("sig_depart_dirigeant"):
        return None
    return Action(
        code="GOV-01",
        priorite=3,
        theme="Gouvernance",
        titre="Sécuriser la transition de direction",
        description=(
            "Un changement de dirigeant a eu lieu récemment. Formaliser la "
            "transmission (délégations, reporting, relations bancaires), "
            "clarifier la feuille de route 12 mois et rassurer les parties "
            "prenantes (banque, assureur-crédit, principaux clients)."
        ),
        declencheur="Changement de dirigeant ou de direction récent",
        cible="Continuité de pilotage et parties prenantes informées",
        suivi="Reporting de gestion, relations bancaires",
        responsable="Direction générale",
        effort="Faible",
        tags=["Gouvernance"],
    )


@rule
def r_contentieux(ctx: PlanContext) -> Optional[Action]:
    if not ctx.data.get("sig_contentieux"):
        return None
    return Action(
        code="GOV-02",
        priorite=2,
        theme="Juridique",
        titre="Chiffrer et provisionner les contentieux",
        description=(
            "Des contentieux importants sont en cours. Évaluer le risque "
            "financier maximal pour chaque dossier avec le conseil juridique, "
            "constituer les provisions correspondantes et négocier des "
            "transactions lorsque le coût du litige dépasse son enjeu. Une "
            "provision explicite renforce la crédibilité des comptes."
        ),
        declencheur="Contentieux importants déclarés",
        cible="Risques chiffrés et provisionnés",
        suivi="Tableau de suivi des litiges, provisions comptabilisées",
        responsable="Direction générale et juridique",
        effort="Moyen",
        tags=["Juridique"],
    )


@rule
def r_age_entreprise(ctx: PlanContext) -> Optional[Action]:
    age = num(ctx.data.get("age_entreprise"))
    if age <= 0 or age >= 3:
        return None
    return Action(
        code="GOV-03",
        priorite=3,
        theme="Gouvernance",
        titre="Structurer le pilotage d'une entreprise récente",
        description=(
            "L'entreprise a moins de trois ans : la mortalité des jeunes "
            "entreprises reste élevée. Mettre en place un tableau de bord "
            "mensuel (trésorerie, BFR, marge par client), un budget de "
            "trésorerie glissant et un accompagnement externe (expert-comptable, "
            "réseau d'accompagnement, mentor)."
        ),
        declencheur=f"Ancienneté = {age:.0f} an(s)",
        cible="Pilotage mensuel formalisé",
        suivi="Tableau de bord mensuel, budget de trésorerie",
        responsable="Direction générale",
        effort="Faible",
        tags=["Pilotage"],
    )


# --------------------------------------------------------------------------- #
# Construction du plan
# --------------------------------------------------------------------------- #

def _formater_montant(value: Optional[float], symbole: str = "") -> str:
    if value is None or not is_number(value):
        return "—"
    v = float(value)
    if abs(v) >= 1_000_000:
        return f"{v / 1_000_000:,.2f} M{symbole}"
    if abs(v) >= 1_000:
        return f"{v / 1_000:,.1f} k{symbole}"
    return f"{v:,.0f} {symbole}".strip()


def build_action_plan(
    data: dict,
    ratios: dict,
    metrics: dict,
    result: ScoreResult,
    benchmark: Optional[dict] = None,
    symbole_devise: str = "",
) -> pd.DataFrame:
    """
    Applique toutes les règles et retourne le plan d'actions trié
    (priorité croissante, puis gain de score décroissant).
    """
    ctx = PlanContext(data=data, ratios=ratios, metrics=metrics,
                      result=result, benchmark=benchmark or {})

    actions: list[Action] = []
    for fn in RULES:
        try:
            action = fn(ctx)
        except Exception:  # pragma: no cover - une règle ne doit jamais bloquer le plan
            action = None
        if action is not None:
            actions.append(action)

    # Évaluation de l'effort restant si l'ensemble des actions est mené
    overrides: dict[str, float] = {}
    for a in actions:
        if a.ratio_cible and a.nouvelle_valeur is not None:
            actuel = ratios.get(a.ratio_cible)
            if not is_number(actuel):
                overrides[a.ratio_cible] = a.nouvelle_valeur
                continue
            # on ne retient que les corrections favorables
            spec = cfg.RATIO_BY_KEY.get(a.ratio_cible)
            ameliore = (
                a.nouvelle_valeur > float(actuel)
                if (spec is None or spec.higher_is_better)
                else a.nouvelle_valeur < float(actuel)
            )
            if ameliore:
                overrides[a.ratio_cible] = a.nouvelle_valeur

    if overrides:
        simule = compute_score(data, ratios=ratios, ratio_overrides=overrides)
        score_cible = simule.score
        pd_cible = simule.pd_expert
    else:
        score_cible = result.score
        pd_cible = result.pd_expert

    rows = []
    for a in actions:
        gain_points = None
        if a.ratio_cible and a.nouvelle_valeur is not None:
            single = compute_score(
                data, ratios=ratios,
                ratio_overrides={a.ratio_cible: a.nouvelle_valeur},
            )
            gain_points = round(single.score - result.score, 1)

        rows.append(
            {
                "Priorité": PRIORITIES[a.priorite]["label"],
                "Horizon": PRIORITIES[a.priorite]["horizon"],
                "_rang": PRIORITIES[a.priorite]["rank"],
                "Code": a.code,
                "Thème": a.theme,
                "Action préventive": a.titre,
                "Déclencheur": a.declencheur,
                "Objectif cible": a.cible,
                "Indicateur de suivi": a.suivi,
                "Responsable suggéré": a.responsable,
                "Effort": a.effort,
                "Gain score (pts)": gain_points,
                "Impact trésorerie estimé": _formater_montant(a.impact_cash, symbole_devise),
                "Impact résultat estimé": _formater_montant(a.impact_resultat, symbole_devise),
                "Description": a.description,
                "Étiquettes": ", ".join(a.tags),
            }
        )

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(
            ["_rang", "Gain score (pts)"], ascending=[True, False]
        ).reset_index(drop=True)
        df = df.drop(columns="_rang")
        df.insert(0, "N°", range(1, len(df) + 1))

    df.attrs["score_cible"] = round(score_cible, 1)
    df.attrs["pd_cible"] = pd_cible
    df.attrs["nb_actions"] = len(actions)
    if df.empty:
        df.attrs["score_cible"] = result.score
        df.attrs["pd_cible"] = result.pd_expert
    return df
