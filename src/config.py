"""
RiskPilot - configuration centrale.

Ce module contient tout ce qui est "paramétrable" par un analyste :
  * le schéma de saisie des données financières (postes de bilan / compte de résultat) ;
  * les indicateurs qualitatifs ("signaux faibles") et leur poids ;
  * les bandes de notation (0-100) de chaque ratio ;
  * les pondérations des dimensions et des moteurs de score ;
  * les repères sectoriels utilisés pour la comparaison.

Modifier uniquement ce fichier permet d'adapter l'outil à un autre référentiel
comptable, à une autre devise ou à d'autres seuils de risque.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

APP_TITLE = "RiskPilot"
APP_SUBTITLE = "Prévision et anticipation des risques financiers des entreprises"

# --------------------------------------------------------------------------- #
# 1. Schéma de saisie
# --------------------------------------------------------------------------- #

#: Devises proposées (libellé -> symbole d'affichage)
CURRENCIES: dict[str, str] = {
    "MAD (DH)": "DH",
    "EUR (€)": "€",
    "USD ($)": "$",
    "XOF (FCFA)": "FCFA",
    "TND (DT)": "DT",
    "DZD (DA)": "DA",
}

GROUPS: list[str] = [
    "Compte de résultat",
    "Bilan - Actif",
    "Bilan - Passif",
    "Effectifs et activité",
    "Signaux faibles (qualitatif)",
]


@dataclass(frozen=True)
class Field:
    """Description d'un poste saisi par l'utilisateur."""

    key: str
    label: str
    group: str
    kind: str = "currency"  # currency | percent | count | bool
    default: float | bool = 0.0
    help: str = ""
    essential: bool = False  # utilisé pour l'onglet de saisie rapide


FIELDS: list[Field] = [
    # ---------------------------- Compte de résultat ---------------------------- #
    Field(
        key="chiffre_affaires",
        label="Chiffre d'affaires net",
        group="Compte de résultat",
        default=10_000_000.0,
        help="Ventes de l'exercice, nettes de TVA et de rabais.",
        essential=True,
    ),
    Field(
        key="achats_consommes",
        label="Achats consommés / coût des ventes",
        group="Compte de résultat",
        default=6_000_000.0,
        help="Achats de marchandises et matières premières consommés.",
        essential=True,
    ),
    Field(
        key="charges_personnel",
        label="Charges de personnel",
        group="Compte de résultat",
        default=2_000_000.0,
        help="Salaires et charges sociales de l'exercice.",
        essential=True,
    ),
    Field(
        key="charges_externes",
        label="Autres charges externes",
        group="Compte de résultat",
        default=800_000.0,
        help="Loyers, énergie, transports, honoraires, assurances...",
        essential=True,
    ),
    Field(
        key="impots_taxes",
        label="Impôts et taxes (hors IS)",
        group="Compte de résultat",
        default=100_000.0,
        help="Taxes locales, patentes, taxe professionnelle...",
    ),
    Field(
        key="dotations_amortissements",
        label="Dotations aux amortissements et provisions",
        group="Compte de résultat",
        default=400_000.0,
        help="Charge non décaissée de l'exercice.",
        essential=True,
    ),
    Field(
        key="charges_financieres",
        label="Charges financières (intérêts)",
        group="Compte de résultat",
        default=150_000.0,
        help="Intérêts et frais bancaires de l'exercice.",
        essential=True,
    ),
    Field(
        key="taux_is",
        label="Taux d'impôt sur les sociétés",
        group="Compte de résultat",
        kind="percent",
        default=0.20,
        help="Taux marginal d'IS appliqué au résultat avant impôt (0,20 = 20 %).",
        essential=True,
    ),
    # ------------------------------ Bilan - Actif ------------------------------ #
    Field(
        key="immobilisations_nettes",
        label="Immobilisations nettes (actif immobilisé)",
        group="Bilan - Actif",
        default=4_000_000.0,
        help="Valeur nette des immobilisations incorporelles et corporelles.",
        essential=True,
    ),
    Field(
        key="stocks",
        label="Stocks et en-cours",
        group="Bilan - Actif",
        default=1_200_000.0,
        help="Valeur nette des stocks de marchandises, matières et produits.",
        essential=True,
    ),
    Field(
        key="creances_clients",
        label="Créances clients et comptes rattachés",
        group="Bilan - Actif",
        default=1_600_000.0,
        help="Créances clients nettes (hors provisions à déduire).",
        essential=True,
    ),
    Field(
        key="autres_actifs_circulants",
        label="Autres actifs circulants",
        group="Bilan - Actif",
        default=200_000.0,
        help="Avances fournisseurs, TVA récupérable, charges constatées d'avance...",
    ),
    Field(
        key="tresorerie",
        label="Trésorerie et équivalents",
        group="Bilan - Actif",
        default=500_000.0,
        help="Comptes bancaires débiteurs, caisses, valeurs mobilières de placement.",
        essential=True,
    ),
    # ----------------------------- Bilan - Passif ------------------------------ #
    Field(
        key="capital_social",
        label="Capital social",
        group="Bilan - Passif",
        default=1_000_000.0,
        help="Capital libéré figurant au passif.",
        essential=True,
    ),
    Field(
        key="reserves_report",
        label="Réserves et report à nouveau",
        group="Bilan - Passif",
        default=800_000.0,
        help="Réserves, report à nouveau et résultat des exercices antérieurs "
        "(hors résultat de l'exercice en cours).",
        essential=True,
    ),
    Field(
        key="dettes_financieres_lt",
        label="Dettes financières à moyen et long terme",
        group="Bilan - Passif",
        default=1_500_000.0,
        help="Emprunts bancaires et crédits-bails à échéance supérieure à un an.",
        essential=True,
    ),
    Field(
        key="concours_bancaires",
        label="Concours bancaires courants / découverts",
        group="Bilan - Passif",
        default=300_000.0,
        help="Découverts, escomptes et crédits de campagne à moins d'un an.",
        essential=True,
    ),
    Field(
        key="dettes_fournisseurs",
        label="Dettes fournisseurs",
        group="Bilan - Passif",
        default=1_400_000.0,
        help="Dettes d'exploitation envers les fournisseurs.",
        essential=True,
    ),
    Field(
        key="dettes_fiscales_sociales",
        label="Dettes fiscales et sociales",
        group="Bilan - Passif",
        default=600_000.0,
        help="TVA à payer, IS, cotisations sociales restant dues...",
        essential=True,
    ),
    Field(
        key="autres_passifs_circulants",
        label="Autres passifs circulants",
        group="Bilan - Passif",
        default=300_000.0,
        help="Clients créditeurs, produits constatés d'avance, dettes diverses.",
    ),
    # ------------------------- Effectifs et activité --------------------------- #
    Field(
        key="annee",
        label="Exercice (année)",
        group="Effectifs et activité",
        kind="count",
        default=2025.0,
        help="Année de clôture de l'exercice analysé.",
        essential=True,
    ),
    Field(
        key="effectif",
        label="Effectif (nombre de salariés)",
        group="Effectifs et activité",
        kind="count",
        default=45.0,
        help="Effectif moyen de l'exercice.",
    ),
    Field(
        key="prev_ca",
        label="Chiffre d'affaires de l'exercice précédent",
        group="Effectifs et activité",
        default=0.0,
        help="Renseigne la croissance si vous n'importez pas d'historique. "
        "Laisser à 0 si inconnu.",
        essential=True,
    ),
    # ---------------------------- Signaux faibles ------------------------------ #
    Field(
        key="part_top_client",
        label="Poids du principal client dans le CA",
        group="Signaux faibles (qualitatif)",
        kind="percent",
        default=0.15,
        help="Concentration du chiffre d'affaires : dépendance commerciale.",
    ),
    Field(
        key="retard_fournisseurs_jours",
        label="Retard moyen de paiement des fournisseurs (jours)",
        group="Signaux faibles (qualitatif)",
        kind="count",
        default=0.0,
        help="Décalage moyen constaté par rapport aux échéances contractuelles.",
    ),
    Field(
        key="age_entreprise",
        label="Âge de l'entreprise (années)",
        group="Signaux faibles (qualitatif)",
        kind="count",
        default=10.0,
        help="Ancienneté ; les entreprises jeunes sont statistiquement plus fragiles.",
    ),
    Field(
        key="sig_incidents_bancaires",
        label="Incidents bancaires / impayés sur 12 mois",
        group="Signaux faibles (qualitatif)",
        kind="bool",
        default=False,
        help="Rejets de prélèvements, chèques impayés, incident BDF...",
    ),
    Field(
        key="sig_retards_salaires",
        label="Retards de paiement des salaires ou cotisations",
        group="Signaux faibles (qualitatif)",
        kind="bool",
        default=False,
        help="Signal de tension de trésorerie très avancée.",
    ),
    Field(
        key="sig_dettes_fiscales_impayees",
        label="Dettes fiscales ou sociales échues non payées",
        group="Signaux faibles (qualitatif)",
        kind="bool",
        default=False,
        help="Échéanciers URSSAF / impôts en cours, majorations de retard.",
    ),
    Field(
        key="sig_pertes_recurrentes",
        label="Pertes sur deux exercices consécutifs ou plus",
        group="Signaux faibles (qualitatif)",
        kind="bool",
        default=False,
        help="Résultats nets négatifs répétés.",
    ),
    Field(
        key="sig_perte_client_majeur",
        label="Perte récente d'un client ou marché significatif",
        group="Signaux faibles (qualitatif)",
        kind="bool",
        default=False,
        help="Rupture de contrat, appel d'offres perdu, donneur d'ordre parti.",
    ),
    Field(
        key="sig_contentieux",
        label="Contentieux importants en cours",
        group="Signaux faibles (qualitatif)",
        kind="bool",
        default=False,
        help="Litiges prud'hommaux, commerciaux ou fiscaux significatifs.",
    ),
    Field(
        key="sig_depart_dirigeant",
        label="Changement de dirigeant ou de direction récent",
        group="Signaux faibles (qualitatif)",
        kind="bool",
        default=False,
        help="Départ non anticipé du dirigeant ou de l'équipe de direction.",
    ),
    Field(
        key="sig_effectif_en_baisse",
        label="Effectif en baisse sur l'exercice",
        group="Signaux faibles (qualitatif)",
        kind="bool",
        default=False,
        help="Réduction des effectifs, souvent annonciatrice d'une perte d'activité.",
    ),
    Field(
        key="sig_audit_reserves",
        label="Réserves ou refus de certif. des comptes",
        group="Signaux faibles (qualitatif)",
        kind="bool",
        default=False,
        help="Observations du commissaire aux comptes sur la continuité d'exploitation.",
    ),
]

FIELD_BY_KEY: dict[str, Field] = {f.key: f for f in FIELDS}
FIELD_GROUPS: dict[str, list[Field]] = {
    g: [f for f in FIELDS if f.group == g] for g in GROUPS
}

FIELD_LABELS: dict[str, str] = {f.key: f.label for f in FIELDS}

#: Malus appliqué au score global (points sur 100) pour chaque signal faible activé.
SIGNAL_WEIGHTS: dict[str, float] = {
    "sig_incidents_bancaires": 6.0,
    "sig_retards_salaires": 8.0,
    "sig_dettes_fiscales_impayees": 6.0,
    "sig_pertes_recurrentes": 7.0,
    "sig_perte_client_majeur": 5.0,
    "sig_contentieux": 4.0,
    "sig_depart_dirigeant": 3.0,
    "sig_effectif_en_baisse": 2.0,
    "sig_audit_reserves": 5.0,
}

#: Malus continus (proportionnels au niveau du signal).
def signal_penalties(data: dict) -> list[tuple[str, float, str]]:
    """Retourne la liste (code, malus, explication) pour les signaux continus."""
    out: list[tuple[str, float, str]] = []

    part = data.get("part_top_client")
    if part:
        if part >= 0.50:
            out.append(("Concentration client extrême", 6.0,
                        f"{part:.0%} du CA sur un seul client (seuil 50 %)."))
        elif part >= 0.30:
            out.append(("Forte dépendance client", 3.0,
                        f"{part:.0%} du CA sur un seul client (seuil 30 %)."))

    retard = data.get("retard_fournisseurs_jours") or 0
    if retard >= 60:
        out.append(("Retards fournisseurs critiques", 5.0,
                    f"{retard:.0f} jours de retard moyen (seuil 60 j)."))
    elif retard >= 30:
        out.append(("Retards fournisseurs anormaux", 2.5,
                    f"{retard:.0f} jours de retard moyen (seuil 30 j)."))

    age = data.get("age_entreprise")
    if age is not None and age < 3:
        out.append(("Entreprise récente", 2.0,
                    f"{age:.0f} année(s) d'activité (seuil 3 ans)."))

    return out


# --------------------------------------------------------------------------- #
# 2. Bandes de notation des ratios
# --------------------------------------------------------------------------- #
# Chaque ratio est noté de 0 (rupture) à 100 (excellent).
# "bands" est une liste de bornes croissantes : (borne_supérieure, note).
# Une borne peut valoir float("inf") pour "au-delà". Les notes ne sont pas
# obligées d'être monotones (ex. trésorerie excessive = trésorerie oisive).

INF = float("inf")

DIMENSIONS: dict[str, dict] = {
    "liquidite": {"label": "Liquidité & trésorerie", "weight": 0.25, "icon": "💧"},
    "structure": {"label": "Structure financière", "weight": 0.25, "icon": "🏛️"},
    "rentabilite": {"label": "Rentabilité", "weight": 0.20, "icon": "📈"},
    "gestion": {"label": "Gestion & rotation", "weight": 0.15, "icon": "🔄"},
    "croissance": {"label": "Croissance & dynamisme", "weight": 0.15, "icon": "🚀"},
}


@dataclass(frozen=True)
class RatioSpec:
    key: str
    label: str
    dimension: str
    unit: str  # ratio | days | percent | x
    bands: list[tuple[float, float]]
    weight: float = 1.0
    benchmark: Optional[float] = None  # valeur de référence "marché"
    help: str = ""
    higher_is_better: bool = True


RATIO_SPECS: list[RatioSpec] = [
    # ------------------------------- Liquidité -------------------------------- #
    RatioSpec(
        key="liquidite_generale",
        label="Liquidité générale",
        dimension="liquidite",
        unit="x",
        weight=1.2,
        benchmark=1.5,
        help="Actif circulant / passif circulant. En dessous de 1, le cycle "
        "d'exploitation ne se finance plus lui-même.",
        bands=[(0.80, 0), (1.00, 15), (1.20, 40), (1.50, 75), (2.00, 100),
               (3.00, 85), (INF, 60)],
    ),
    RatioSpec(
        key="liquidite_immediate",
        label="Liquidité immédiate (acid test)",
        dimension="liquidite",
        unit="x",
        weight=0.8,
        benchmark=0.9,
        help="(Créances clients + trésorerie) / passif circulant. Mesure la "
        "capacité à payer sans vendre les stocks.",
        bands=[(0.40, 0), (0.60, 25), (0.80, 55), (1.00, 85), (INF, 100)],
    ),
    RatioSpec(
        key="tresorerie_jours_ca",
        label="Trésorerie en jours de CA",
        dimension="liquidite",
        unit="days",
        weight=1.0,
        benchmark=18,
        help="Trésorerie rapportée au chiffre d'affaires journalier.",
        bands=[(0, 0), (5, 20), (15, 45), (30, 80), (60, 100), (120, 85),
               (INF, 65)],
    ),
    RatioSpec(
        key="bfr_jours_ca",
        label="BFR en jours de CA",
        dimension="liquidite",
        unit="days",
        weight=0.9,
        benchmark=60,
        higher_is_better=False,
        help="Besoin en fonds de roulement d'exploitation. Un BFR élevé "
        "consomme de la trésorerie.",
        bands=[(-30, 70), (0, 100), (30, 90), (60, 75), (90, 50),
               (120, 25), (INF, 5)],
    ),
    # ------------------------------- Structure -------------------------------- #
    RatioSpec(
        key="autonomie_financiere",
        label="Autonomie financière (capitaux propres / total bilan)",
        dimension="structure",
        unit="percent",
        weight=1.3,
        benchmark=0.30,
        help="Part des actifs financée par les fonds propres. Sous 20 %, la "
        "structure est fragile.",
        bands=[(0.05, 0), (0.10, 15), (0.20, 40), (0.30, 70), (0.40, 90),
               (INF, 100)],
    ),
    RatioSpec(
        key="levier_dettes_fin_cp",
        label="Levier (dettes financières / capitaux propres)",
        dimension="structure",
        unit="x",
        weight=1.1,
        benchmark=1.0,
        higher_is_better=False,
        help="Gearing : niveau d'endettement bancaire rapporté aux fonds propres.",
        bands=[(0.30, 100), (0.70, 90), (1.20, 75), (2.00, 50), (3.00, 25),
               (INF, 5)],
    ),
    RatioSpec(
        key="capacite_remboursement",
        label="Capacité de remboursement (dettes financières / EBE)",
        dimension="structure",
        unit="x",
        weight=1.1,
        benchmark=3.0,
        higher_is_better=False,
        help="Nombre d'années d'EBE nécessaires pour rembourser la dette "
        "financière. Au-delà de 5 ans, alerte.",
        bands=[(1.0, 100), (2.0, 85), (3.0, 65), (4.0, 45), (5.0, 25),
               (INF, 5)],
    ),
    RatioSpec(
        key="poids_dettes_financieres",
        label="Poids des dettes financières dans le passif",
        dimension="structure",
        unit="percent",
        weight=0.7,
        benchmark=0.25,
        higher_is_better=False,
        help="Dettes financières / total du passif.",
        bands=[(0.10, 100), (0.20, 90), (0.30, 70), (0.45, 45), (0.60, 20),
               (INF, 5)],
    ),
    # ------------------------------- Rentabilité ------------------------------ #
    RatioSpec(
        key="marge_ebe",
        label="Marge d'EBE (excédent brut d'exploitation / CA)",
        dimension="rentabilite",
        unit="percent",
        weight=1.3,
        benchmark=0.08,
        help="Rentabilité opérationnelle avant amortissements : capacité de "
        "l'activité à générer du cash.",
        bands=[(-0.05, 0), (0.00, 15), (0.03, 40), (0.07, 70), (0.12, 90),
               (INF, 100)],
    ),
    RatioSpec(
        key="marge_nette",
        label="Marge nette (résultat net / CA)",
        dimension="rentabilite",
        unit="percent",
        weight=1.0,
        benchmark=0.03,
        help="Rentabilité finale après charges financières et impôt.",
        bands=[(-0.03, 0), (0.00, 20), (0.02, 50), (0.04, 75), (0.08, 95),
               (INF, 100)],
    ),
    RatioSpec(
        key="roe",
        label="Rentabilité des capitaux propres (ROE)",
        dimension="rentabilite",
        unit="percent",
        weight=0.9,
        benchmark=0.08,
        help="Résultat net / capitaux propres.",
        bands=[(-0.05, 0), (0.00, 25), (0.05, 55), (0.10, 80), (0.18, 100),
               (INF, 95)],
    ),
    RatioSpec(
        key="roce",
        label="Rentabilité des capitaux employés (ROCE)",
        dimension="rentabilite",
        unit="percent",
        weight=0.8,
        benchmark=0.07,
        help="Résultat d'exploitation / (capitaux propres + dettes financières). "
        "À comparer au coût de la dette.",
        bands=[(-0.02, 0), (0.00, 20), (0.04, 50), (0.08, 80), (0.15, 100),
               (INF, 95)],
    ),
    # --------------------------- Gestion et rotation -------------------------- #
    RatioSpec(
        key="dso",
        label="Délai de règlement clients (DSO)",
        dimension="gestion",
        unit="days",
        weight=1.1,
        benchmark=55,
        higher_is_better=False,
        help="Créances clients / CA × 365. Chaque jour gagné libère du cash.",
        bands=[(25, 100), (40, 90), (55, 75), (75, 50), (100, 25), (INF, 5)],
    ),
    RatioSpec(
        key="dio",
        label="Durée d'écoulement des stocks (DIO)",
        dimension="gestion",
        unit="days",
        weight=0.8,
        benchmark=60,
        higher_is_better=False,
        help="Stocks / achats consommés × 365.",
        bands=[(20, 100), (40, 90), (60, 75), (90, 50), (140, 25), (INF, 5)],
    ),
    RatioSpec(
        key="dpo",
        label="Délai de règlement fournisseurs (DPO)",
        dimension="gestion",
        unit="days",
        weight=0.7,
        benchmark=55,
        help="Dettes fournisseurs / achats × 365. Un délai long finance "
        "l'exploitation, mais un délai excessif signale des difficultés.",
        bands=[(15, 40), (30, 70), (50, 100), (70, 90), (90, 60), (INF, 30)],
    ),
    RatioSpec(
        key="cycle_conversion",
        label="Cycle de conversion de trésorerie",
        dimension="gestion",
        unit="days",
        weight=1.0,
        benchmark=55,
        higher_is_better=False,
        help="DSO + DIO − DPO : nombre de jours à financer par la trésorerie.",
        bands=[(-30, 70), (0, 100), (30, 90), (60, 65), (90, 40), (120, 15),
               (INF, 0)],
    ),
    RatioSpec(
        key="rotation_actif",
        label="Rotation de l'actif (CA / total actif)",
        dimension="gestion",
        unit="x",
        weight=0.7,
        benchmark=1.2,
        help="Efficacité de l'utilisation du patrimoine pour produire du CA.",
        bands=[(0.30, 10), (0.60, 40), (0.90, 65), (1.20, 85), (INF, 100)],
    ),
    # ------------------------------- Croissance ------------------------------ #
    RatioSpec(
        key="croissance_ca",
        label="Croissance du chiffre d'affaires",
        dimension="croissance",
        unit="percent",
        weight=1.2,
        benchmark=0.03,
        help="Variation du CA par rapport à l'exercice précédent.",
        bands=[(-0.15, 0), (-0.05, 25), (0.00, 45), (0.03, 65), (0.08, 85),
               (INF, 100)],
    ),
    RatioSpec(
        key="ca_par_salarie",
        label="Chiffre d'affaires par salarié",
        dimension="croissance",
        unit="currency",
        weight=0.6,
        benchmark=None,
        help="Productivité apparente du travail.",
        bands=[(30_000, 10), (60_000, 35), (100_000, 60), (180_000, 85),
               (INF, 100)],
    ),
]

RATIO_BY_KEY: dict[str, RatioSpec] = {r.key: r for r in RATIO_SPECS}

# --------------------------------------------------------------------------- #
# 3. Moteur de score
# --------------------------------------------------------------------------- #

#: Pondération des trois moteurs dans la probabilité de défaut combinée.
#: Les moteurs indisponibles voient leur poids redistribué automatiquement.
ENGINE_WEIGHTS: dict[str, float] = {
    "expert": 0.45,
    "altman": 0.25,
    "ml": 0.30,
}

#: Classes de risque (score global 0-100, plus haut = plus sûr).
RISK_CLASSES: list[dict] = [
    {"code": "E", "label": "Critique", "min": 0, "max": 35, "pd": 0.35,
     "color": "#B3261E", "comment": "Signes de défaillance avérés : agir immédiatement."},
    {"code": "D", "label": "Élevé", "min": 35, "max": 50, "pd": 0.18,
     "color": "#E8710A", "comment": "Fragilité marquée : plan de redressement à activer."},
    {"code": "C", "label": "Sensible", "min": 50, "max": 65, "pd": 0.08,
     "color": "#F2A900", "comment": "Vigilance renforcée : surveiller les ratios clés."},
    {"code": "B", "label": "Modéré", "min": 65, "max": 80, "pd": 0.035,
     "color": "#7CB342", "comment": "Risque maîtrisé, quelques points de progrès."},
    {"code": "A", "label": "Faible", "min": 80, "max": 101, "pd": 0.012,
     "color": "#2E7D32", "comment": "Situation financière saine."},
]

#: Correspondance Altman Z' -> probabilité de défaut indicative (interpolation linéaire).
ALTMAN_PD_CURVE: list[tuple[float, float]] = [
    (0.00, 0.62),
    (0.70, 0.50),
    (1.23, 0.38),
    (1.80, 0.24),
    (2.60, 0.10),
    (2.90, 0.055),
    (4.00, 0.020),
    (6.00, 0.008),
    (9.00, 0.004),
]

#: Zones d'interprétation de l'Altman Z'-Score (entreprises non cotées).
ALTMAN_ZONES: list[dict] = [
    {"label": "Zone saine", "min": 2.90, "color": "#2E7D32"},
    {"label": "Zone grise", "min": 1.23, "color": "#F2A900"},
    {"label": "Zone de détresse", "min": -1e9, "color": "#B3261E"},
]

#: Seuils de détection d'anomalies destinés aux alertes automatiques.
ALERT_THRESHOLDS: dict[str, dict] = {
    "tresorerie_jours_ca": {"op": "<", "value": 5.0, "level": "critique",
                            "msg": "Trésorerie inférieure à 5 jours de CA."},
    "liquidite_generale": {"op": "<", "value": 1.0, "level": "critique",
                           "msg": "Actif circulant insuffisant pour couvrir le passif circulant."},
    "autonomie_financiere": {"op": "<", "value": 0.20, "level": "eleve",
                             "msg": "Capitaux propres inférieurs à 20 % du bilan."},
    "capacite_remboursement": {"op": ">", "value": 4.0, "level": "eleve",
                               "msg": "Dette financière supérieure à 4 ans d'EBE."},
    "marge_ebe": {"op": "<", "value": 0.0, "level": "critique",
                  "msg": "EBE négatif : l'exploitation détruit du cash."},
    "resultat_net": {"op": "<", "value": 0.0, "level": "moyen",
                     "msg": "Résultat net déficitaire."},
    "cycle_conversion": {"op": ">", "value": 90.0, "level": "moyen",
                         "msg": "Cycle de conversion supérieur à 90 jours."},
    "croissance_ca": {"op": "<", "value": -0.10, "level": "eleve",
                      "msg": "Chiffre d'affaires en recul de plus de 10 %."},
    "capitaux_propres": {"op": "<", "value": 0.0, "level": "critique",
                         "msg": "Capitaux propres négatifs : capitaux propres < capital social."},
}

#: Repères sectoriels (médianes indicatives) utilisés pour le positionnement.
SECTOR_BENCHMARKS: dict[str, dict[str, float]] = {
    "Agro-industrie": {
        "liquidite_generale": 1.35, "autonomie_financiere": 0.30,
        "levier_dettes_fin_cp": 1.10, "marge_ebe": 0.08, "marge_nette": 0.025,
        "dso": 50.0, "dio": 60.0, "dpo": 55.0, "cycle_conversion": 55.0,
        "croissance_ca": 0.03,
    },
    "Tourisme & Hôtellerie": {
        "liquidite_generale": 1.15, "autonomie_financiere": 0.28,
        "levier_dettes_fin_cp": 1.30, "marge_ebe": 0.14, "marge_nette": 0.03,
        "dso": 30.0, "dio": 10.0, "dpo": 50.0, "cycle_conversion": -10.0,
        "croissance_ca": 0.05,
    },
    "BTP & Immobilier": {
        "liquidite_generale": 1.20, "autonomie_financiere": 0.22,
        "levier_dettes_fin_cp": 1.35, "marge_ebe": 0.07, "marge_nette": 0.025,
        "dso": 80.0, "dio": 45.0, "dpo": 75.0, "cycle_conversion": 50.0,
        "croissance_ca": 0.04,
    },
    "Commerce & Distribution": {
        "liquidite_generale": 1.25, "autonomie_financiere": 0.26,
        "levier_dettes_fin_cp": 1.20, "marge_ebe": 0.05, "marge_nette": 0.02,
        "dso": 35.0, "dio": 55.0, "dpo": 50.0, "cycle_conversion": 40.0,
        "croissance_ca": 0.04,
    },
    "Industrie manufacturière": {
        "liquidite_generale": 1.45, "autonomie_financiere": 0.32,
        "levier_dettes_fin_cp": 1.00, "marge_ebe": 0.09, "marge_nette": 0.03,
        "dso": 55.0, "dio": 75.0, "dpo": 60.0, "cycle_conversion": 70.0,
        "croissance_ca": 0.03,
    },
    "Commerce / distribution": {
        "liquidite_generale": 1.25, "autonomie_financiere": 0.26,
        "levier_dettes_fin_cp": 1.20, "marge_ebe": 0.05, "marge_nette": 0.02,
        "dso": 35.0, "dio": 55.0, "dpo": 50.0, "cycle_conversion": 40.0,
        "croissance_ca": 0.04,
    },
    "BTP / construction": {
        "liquidite_generale": 1.20, "autonomie_financiere": 0.22,
        "levier_dettes_fin_cp": 1.35, "marge_ebe": 0.06, "marge_nette": 0.02,
        "dso": 80.0, "dio": 30.0, "dpo": 75.0, "cycle_conversion": 35.0,
        "croissance_ca": 0.03,
    },
    "Services / conseil": {
        "liquidite_generale": 1.60, "autonomie_financiere": 0.38,
        "levier_dettes_fin_cp": 0.70, "marge_ebe": 0.12, "marge_nette": 0.05,
        "dso": 60.0, "dio": 5.0, "dpo": 45.0, "cycle_conversion": 20.0,
        "croissance_ca": 0.05,
    },
    "Transport et logistique": {
        "liquidite_generale": 1.15, "autonomie_financiere": 0.25,
        "levier_dettes_fin_cp": 1.50, "marge_ebe": 0.11, "marge_nette": 0.03,
        "dso": 55.0, "dio": 10.0, "dpo": 45.0, "cycle_conversion": 20.0,
        "croissance_ca": 0.04,
    },
    "Agroalimentaire": {
        "liquidite_generale": 1.35, "autonomie_financiere": 0.30,
        "levier_dettes_fin_cp": 1.10, "marge_ebe": 0.08, "marge_nette": 0.025,
        "dso": 50.0, "dio": 60.0, "dpo": 55.0, "cycle_conversion": 55.0,
        "croissance_ca": 0.03,
    },
    "Autre / non précisé": {},
}

SECTORS: list[str] = list(SECTOR_BENCHMARKS.keys())

# --------------------------------------------------------------------------- #
# 4. Prévisions
# --------------------------------------------------------------------------- #

DEFAULT_SCENARIOS: dict[str, dict] = {
    "Base": {
        "description": "Poursuite des tendances actuelles, sans dégradation.",
        "croissance_ca": 0.03, "evolution_marge_ebe": 0.00,
        "variation_dso": 0.0, "variation_dio": 0.0, "variation_dpo": 0.0,
        "capex_pct_ca": 0.030, "taux_interet_dette": 0.06,
        "payout_dividendes": 0.20, "remboursement_dette": 0.15,
    },
    "Pessimiste": {
        "description": "Perte de marchés, allongement des délais de paiement, "
        "hausse des taux.",
        "croissance_ca": -0.10, "evolution_marge_ebe": -0.030,
        "variation_dso": 20.0, "variation_dio": 15.0, "variation_dpo": -10.0,
        "capex_pct_ca": 0.015, "taux_interet_dette": 0.09,
        "payout_dividendes": 0.00, "remboursement_dette": 0.15,
    },
    "Optimiste": {
        "description": "Nouveaux contrats, amélioration de la marge et du BFR.",
        "croissance_ca": 0.12, "evolution_marge_ebe": 0.020,
        "variation_dso": -10.0, "variation_dio": -5.0, "variation_dpo": 5.0,
        "capex_pct_ca": 0.045, "taux_interet_dette": 0.055,
        "payout_dividendes": 0.25, "remboursement_dette": 0.15,
    },
}

FORECAST_HORIZONS: list[int] = [1, 2, 3, 4, 5]
