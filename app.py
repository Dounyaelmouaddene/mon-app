"""
RiskPilot — Prévision et anticipation des risques financiers des entreprises.

Application Streamlit : saisie ou import des données comptables, diagnostic
graphique, score de risque (expert + Altman + modèle d'apprentissage),
projections sur plusieurs exercices et plan d'actions préventives.

Lancement :  streamlit run app.py
"""

from __future__ import annotations

import io
from typing import Any, Optional

import pandas as pd
import streamlit as st

from src import actions as actions_mod
from src import charts, config as cfg, forecast, io_utils, ml_model, scoring
from src.ratios import (
    AGGREGATE_LABELS,
    clean_ratios,
    compute_aggregates,
    compute_altman,
    compute_ratios,
    is_number,
    num,
)
from src.scoring import compute_score

# --------------------------------------------------------------------------- #
# Configuration de la page
# --------------------------------------------------------------------------- #

st.set_page_config(
    page_title="RiskPilot — Risque financier",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


CSS = """
<style>

/* ==============================
   RISK PILOT - DARK PREMIUM THEME
   ============================== */

/* 1. GLOBAL BACKGROUND */
.stApp {
    background: linear-gradient(135deg, #0B1220 0%, #101C30 55%, #0D1728 100%);
    color: #F4F7FC;
}

/* Main content */
.main .block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1450px;
}

/* 2. HIDE UNNECESSARY STREAMLIT ELEMENTS */
/* Restaurer la flèche / bouton d'ouverture & fermeture de la sidebar */
[data-testid="collapsedControl"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarCollapseButton"] button,
[data-testid="collapsedControl"] button {
    display: flex !important;
    visibility: visible !important;
    opacity: 1 !important;
    pointer-events: auto !important;
    color: #13D6C0 !important;
}

/* S'assurer que le SVG de la flèche reste visible */
[data-testid="collapsedControl"] svg,
[data-testid="stSidebarCollapsedControl"] svg,
[data-testid="stSidebarCollapseButton"] svg {
    display: inline-block !important;
    visibility: visible !important;
    opacity: 1 !important;
    color: #13D6C0 !important;
    fill: currentColor !important;
}
#MainMenu,
a[href*="github.com"],
button[title*="Fork"],
button[aria-label*="Fork"] {
    display: none !important;
}

/* Keep Streamlit header visible */
header[data-testid="stHeader"] {
    visibility: visible !important;
    display: flex !important;
}

/* Restore sidebar navigation controls */
[data-testid="stSidebarCollapsedControl"] {
    display: flex !important;
    visibility: visible !important;
    opacity: 1 !important;
    pointer-events: auto !important;
}
/* 3. SIDEBAR */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #111D30, #0B1424);
    border-right: 1px solid #263B55;
}

section[data-testid="stSidebar"] * {
    color: #E2EAF5;
}

/* 4. HEADINGS */
h1 {
    color: #FFFFFF !important;
    font-weight: 800 !important;
    letter-spacing: -1px;
}

h2, h3 {
    color: #EAF4FF !important;
    font-weight: 700 !important;
}

/* 5. PARAGRAPHS */
p, label, .stMarkdown {
    color: #D5E1F0;
}

/* 6. METRIC CARDS */
div[data-testid="stMetric"] {
    background: linear-gradient(145deg, #1A2B43, #142238);
    border: 1px solid #294663;
    border-radius: 16px;
    padding: 20px;
    box-shadow: 0 5px 18px rgba(0,0,0,0.20);
    transition: all 0.25s ease;
}

div[data-testid="stMetric"]:hover {
    border-color: #13D6C0;
    transform: translateY(-3px);
    box-shadow: 0 8px 25px rgba(19,214,192,0.12);
}

div[data-testid="stMetricLabel"] {
    color: #AFC2D9 !important;
    font-weight: 600;
}

div[data-testid="stMetricValue"] {
    color: #13D6C0 !important;
    font-weight: 800;
}

/* 7. BUTTONS */
.stButton > button,
.stDownloadButton > button {
    background: linear-gradient(135deg, #13BFAE, #168BDB);
    color: #FFFFFF !important;
    border: none;
    border-radius: 10px;
    padding: 0.65rem 1.3rem;
    font-weight: 700;
    transition: all 0.25s ease;
}

.stButton > button:hover,
.stDownloadButton > button:hover {
    background: linear-gradient(135deg, #18E0CA, #3985FF);
    box-shadow: 0 5px 18px rgba(19,214,192,0.25);
    transform: translateY(-2px);
}

/* 8. INPUTS */
.stTextInput input,
.stNumberInput input,
.stTextArea textarea,
.stSelectbox div[data-baseweb="select"] {
    background-color: #18283E !important;
    color: #FFFFFF !important;
    border: 1px solid #34516F !important;
    border-radius: 9px !important;
}

/* 9. DATAFRAMES */
div[data-testid="stDataFrame"] {
    border: 1px solid #294663;
    border-radius: 12px;
    overflow: hidden;
}

/* 10. TABS */
button[data-baseweb="tab"] {
    color: #AFC2D9 !important;
    font-weight: 600;
}

button[data-baseweb="tab"][aria-selected="true"] {
    color: #13D6C0 !important;
    border-bottom-color: #13D6C0 !important;
}

/* 11. ALERTS */
div[data-testid="stAlert"] {
    border-radius: 12px;
    border: 1px solid #34516F;
}

/* 12. DIVIDERS */
hr {
    border-color: #294663 !important;
}

/* 13. SCROLLBAR */
::-webkit-scrollbar {
    width: 8px;
}

::-webkit-scrollbar-track {
    background: #0B1220;
}

::-webkit-scrollbar-thumb {
    background: #34516F;
    border-radius: 10px;
}

::-webkit-scrollbar-thumb:hover {
    background: #13D6C0;
}

/* ===== RISK PILOT 2.0 - VISUAL FIXES ===== */

/* Header blanc */
header[data-testid="stHeader"] {
    background: #0B1220 !important;
}

.stApp {
    background: #0B1220 !important;
}

/* Barre supérieure */
[data-testid="stDecoration"] {
    background: linear-gradient(90deg, #13D6C0, #3985FF) !important;
}

/* Menus déroulants */
div[data-baseweb="select"] > div {
    background-color: #18283E !important;
    border: 1px solid #34516F !important;
    color: #FFFFFF !important;
}

div[data-baseweb="select"] span,
div[data-baseweb="select"] input {
    color: #FFFFFF !important;
}

/* Options des menus */
ul[data-testid="stVirtualDropdown"] {
    background-color: #18283E !important;
}

li[role="option"] {
    background-color: #18283E !important;
    color: #FFFFFF !important;
}

li[role="option"]:hover {
    background-color: #254563 !important;
}

/* Champs de saisie */
input, textarea {
    background-color: #18283E !important;
    color: #FFFFFF !important;
}

/* Séparation des sections */
div[data-testid="stVerticalBlockBorderWrapper"] {
    border-color: #294663 !important;
    border-radius: 14px !important;
}

/* Liens */
a {
    color: #13D6C0 !important;
}

/* Sidebar navigation */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #111D30, #0B1424) !important;
}
div[data-testid="stAlert"] p,
div[data-testid="stAlert"] div {
    color: #0F172A !important;
    font-weight: 600 !important;
}

</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# --------------------------------------------------------------------------- #
# État de session
# --------------------------------------------------------------------------- #

def _valeurs_par_defaut() -> dict:
    return {
        f.key: (False if f.kind == "bool" else num(f.default))
        for f in cfg.FIELDS
    }


def _init_state() -> None:
    if "donnees" not in st.session_state:
        st.session_state["donnees"] = _valeurs_par_defaut()
    if "entreprise" not in st.session_state:
        st.session_state["entreprise"] = "Entreprise de démonstration"
    if "secteur" not in st.session_state:
        st.session_state["secteur"] = "Industrie manufacturière"
    if "devise" not in st.session_state:
        st.session_state["devise"] = "MAD (DH)"
    if "historique" not in st.session_state:
        st.session_state["historique"] = pd.DataFrame()
    if "portefeuille" not in st.session_state:
        st.session_state["portefeuille"] = pd.DataFrame()
    if "horizon" not in st.session_state:
        st.session_state["horizon"] = 3
    if "scenario" not in st.session_state:
        st.session_state["scenario"] = "Base"
    if "hypotheses" not in st.session_state:
        st.session_state["hypotheses"] = forecast.assumptions_from_scenario("Base")
    if "ml_actif" not in st.session_state:
        st.session_state["ml_actif"] = True
    if "donnees_ml" not in st.session_state:
        st.session_state["donnees_ml"] = ""

    # Un jeu de données peut être chargé depuis n'importe quelle page : il est
    # mis en attente puis appliqué ici, avant que les widgets ne soient créés.
    en_attente = st.session_state.pop("_jeu_en_attente", None)
    if en_attente:
        complet = _valeurs_par_defaut()
        complet.update(
            {k: v for k, v in en_attente["donnees"].items() if k in complet}
        )
        st.session_state["donnees"] = complet
        if en_attente.get("nom"):
            st.session_state["entreprise"] = str(en_attente["nom"])
        if en_attente.get("secteur"):
            st.session_state["secteur"] = str(en_attente["secteur"])
        _sync_widgets(complet)


def symbole() -> str:
    return cfg.CURRENCIES.get(st.session_state["devise"], "")


def _sync_widgets(donnees: dict) -> None:
    """Aligne les widgets de saisie sur un jeu de données chargé."""
    for f in cfg.FIELDS:
        valeur = donnees.get(f.key, f.default)
        if f.kind == "bool":
            st.session_state[f"input_{f.key}"] = bool(valeur)
        elif f.kind == "percent":
            st.session_state[f"input_{f.key}"] = float(num(valeur, 0.0)) * 100.0
        elif f.kind == "count":
            st.session_state[f"input_{f.key}"] = int(num(valeur, 0.0))
        else:
            st.session_state[f"input_{f.key}"] = float(num(valeur, 0.0))


def charger_donnees(nouvelles: dict, nom: Optional[str] = None,
                    secteur: Optional[str] = None) -> None:
    """
    Charge un jeu de données dans la session et relance l'application.

    Le chargement est différé : les widgets ne peuvent pas être modifiés après
    leur instanciation, l'application est donc relancée et la substitution est
    appliquée au démarrage du script suivant.
    """
    st.session_state["_jeu_en_attente"] = {
        "donnees": dict(nouvelles), "nom": nom, "secteur": secteur,
    }
    st.rerun()


# --------------------------------------------------------------------------- #
# Moteur d'analyse (pipeline commun à toutes les pages)
# --------------------------------------------------------------------------- #

def prev_ca_effectif(donnees: dict, historique: pd.DataFrame) -> float:
    """Chiffre d'affaires de l'exercice précédent (historique prioritaire)."""
    annee = int(num(donnees.get("annee"), 0))
    if historique is not None and not historique.empty and "annee" in historique.columns:
        passe = historique[historique["annee"] < annee]
        if not passe.empty:
            derniere = passe.sort_values("annee").iloc[-1]
            if is_number(derniere.get("chiffre_affaires")):
                return float(derniere["chiffre_affaires"])
    return num(donnees.get("prev_ca"))


@st.cache_resource(show_spinner="Entraînement du modèle de probabilité de défaut…")
def charger_modele(cle_donnees: str, seed: int = 42) -> ml_model.MLResult:
    """Entraîne (une seule fois) le modèle d'apprentissage automatique."""
    df = None
    if cle_donnees:
        try:
            df = pd.read_json(io.StringIO(cle_donnees))
        except Exception:
            df = None
    return ml_model.train_model(user_df=df, seed=seed)


def analyse(donnees: dict, prev_ca: Optional[float] = None,
            modele: Optional[ml_model.MLResult] = None) -> dict:
    """Pipeline complet : agrégats -> ratios -> score -> Altman -> alertes -> PD."""
    agg = compute_aggregates(donnees)
    ratios = compute_ratios(donnees, prev_ca=prev_ca)
    result = compute_score(donnees, ratios=ratios)
    altman = compute_altman(donnees, agg)
    alertes = scoring.compute_alerts(agg, ratios, altman)

    pd_ml: Optional[float] = None
    contributions = pd.DataFrame()
    if modele is not None and modele.available:
        features = ml_model.features_from_ratios(ratios)
        pd_ml = modele.predict_pd(features)
        contributions = modele.contribution_frame(features)

    pd_combinee, poids = scoring.combine_pd(
        pd_expert=result.pd_expert,
        pd_altman=altman.get("pd"),
        pd_ml=pd_ml,
    )

    return {
        "donnees": donnees,
        "aggregates": agg,
        "ratios": ratios,
        "result": result,
        "altman": altman,
        "alertes": alertes,
        "pd_ml": pd_ml,
        "contributions": contributions,
        "pd_combinee": pd_combinee,
        "poids_pd": poids,
    }


def modele_courant() -> Optional[ml_model.MLResult]:
    if not st.session_state.get("ml_actif", True):
        return None
    return charger_modele(st.session_state.get("donnees_ml", ""))


# --------------------------------------------------------------------------- #
# Helpers de formatage
# --------------------------------------------------------------------------- #

def m(value: Any, dec: int = 0) -> str:
    """Formate un montant dans la devise courante."""
    v = num(value)
    if abs(v) >= 1_000_000:
        return f"{v / 1_000_000:,.2f} M{symbole()}"
    if abs(v) >= 10_000:
        return f"{v / 1_000:,.1f} k{symbole()}"
    return f"{v:,.{dec}f} {symbole()}".strip()


def formater_valeur(valeur: Any, unite: str, dec: int = 2) -> str:
    if not is_number(valeur):
        return "n.d."
    v = float(valeur)
    if unite == "percent":
        return f"{v:.1%}"
    if unite == "days":
        return f"{v:.0f} j"
    if unite == "x":
        return f"{v:,.{dec}f}x"
    if unite == "currency":
        return m(v)
    return f"{v:,.{dec}f}"


def badge(texte: str, couleur: str) -> str:
    return f"<span class='rp-badge' style='background:{couleur}'>{texte}</span>"


def libelle_ecart(valeur: Any, reference: Any, unite: str,
                  higher_is_better: bool = True) -> tuple[str, str]:
    """Compare un ratio à sa référence et retourne (texte, couleur)."""
    if not is_number(valeur) or not is_number(reference) or float(reference) == 0:
        return "—", "#8E9AAF"
    ecart = float(valeur) - float(reference)
    favorable = (ecart >= 0) if higher_is_better else (ecart <= 0)
    signe = "+" if ecart >= 0 else "−"
    if unite == "percent":
        texte = f"{signe}{abs(ecart):.1%}"
    elif unite == "days":
        texte = f"{signe}{abs(ecart):.0f} j"
    else:
        texte = f"{signe}{abs(ecart):.2f}"
    return texte, ("#2E7D32" if favorable else "#B3261E")


# --------------------------------------------------------------------------- #
# Barre latérale
# --------------------------------------------------------------------------- #

PAGES = [
    "🏠 Accueil & méthode",
    "📝 Saisie des données",
    "📊 Diagnostic financier",
    "⚠️ Score de risque & alertes",
    "🔮 Prévisions & scénarios",
    "🛠️ Plan d'actions préventives",
    "🏢 Portefeuille multi-entreprises",
    "🧠 Modèle d'apprentissage",
]


def sidebar() -> str:
    with st.sidebar:
        st.markdown(
            f"<h2 style='margin-bottom:0'>{cfg.APP_TITLE}</h2>"
            "<p class='rp-small'>Analyse prédictive du risque financier</p>",
            unsafe_allow_html=True,
        )
        page = st.radio("Navigation", PAGES, label_visibility="collapsed")

        st.divider()
        st.session_state["entreprise"] = st.text_input(
            "Entreprise analysée", value=st.session_state["entreprise"]
        )
        st.session_state["secteur"] = st.selectbox(
            "Secteur d'activité",
            cfg.SECTORS,
            index=cfg.SECTORS.index(st.session_state["secteur"])
            if st.session_state["secteur"] in cfg.SECTORS else 0,
        )
        st.session_state["devise"] = st.selectbox(
            "Devise", list(cfg.CURRENCIES.keys()),
            index=list(cfg.CURRENCIES.keys()).index(st.session_state["devise"]),
        )
        st.session_state["ml_actif"] = st.toggle(
            "Intégrer le modèle d'apprentissage",
            value=st.session_state["ml_actif"],
            help="Ajoute la probabilité de défaut prédite par le modèle "
                 "d'apprentissage à la probabilité combinée.",
        )

        st.divider()
        donnees = st.session_state["donnees"]
        prev_ca = prev_ca_effectif(donnees, st.session_state["historique"])
        analyse_rapide = analyse(donnees, prev_ca=prev_ca, modele=None)
        result = analyse_rapide["result"]
        cls = result.cls

        st.markdown("**Situation actuelle**")
        st.markdown(badge(f"Classe {cls['code']} — {cls['label']}", cls["color"]),
                    unsafe_allow_html=True)
        st.markdown(
            f"<p class='rp-small'>Score : <b>{result.score:.1f}/100</b> · "
            f"PD expert : <b>{result.pd_expert:.1%}</b><br>"
            f"Exercice {int(num(donnees.get('annee')))} · "
            f"CA {m(donnees.get('chiffre_affaires'))}</p>",
            unsafe_allow_html=True,
        )
        if len(analyse_rapide["alertes"]):
            st.caption(f"{len(analyse_rapide['alertes'])} alerte(s) détectée(s)")

        st.divider()
        st.caption(
            "Outil d'aide à la décision. Les résultats ne constituent ni un audit "
            "ni un avis juridique et ne remplacent pas l'analyse d'un expert."
        )
    return page


# --------------------------------------------------------------------------- #
# Page : accueil et méthode
# --------------------------------------------------------------------------- #

def page_accueil() -> None:

    # ===== STYLE DE LA PAGE D'ACCUEIL =====
    st.markdown("""
    <style>
    .rp-home-hero {
        background: linear-gradient(120deg, #142B46 0%, #153C55 55%, #075E68 100%);
        border: 1px solid #267C88;
        border-radius: 22px;
        padding: 35px 32px;
        margin: 5px 0 25px 0;
        box-shadow: 0 12px 35px rgba(0,0,0,0.25);
    }

    .rp-home-tag {
        color: #48E4D0;
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 2px;
        text-transform: uppercase;
    }

    .rp-home-title {
        color: #FFFFFF;
        font-size: 42px;
        font-weight: 900;
        margin: 14px 0 8px 0;
    }

    .rp-home-subtitle {
        color: #C9E8F0;
        font-size: 17px;
        line-height: 1.6;
    }

    .rp-home-description {
        color: #D7E4F2;
        font-size: 15px;
        line-height: 1.8;
        margin: 20px 4px 25px 4px;
    }

    .rp-step-card {
        background: linear-gradient(145deg, #1A2B43, #142238);
        border: 1px solid #34516F;
        border-radius: 16px;
        padding: 22px 20px;
        min-height: 155px;
        margin-bottom: 12px;
        transition: all 0.25s ease;
    }

    .rp-step-number {
        display: inline-block;
        background: linear-gradient(135deg, #13D6C0, #3985FF);
        color: #FFFFFF;
        font-size: 17px;
        font-weight: 900;
        padding: 7px 12px;
        border-radius: 9px;
        margin-bottom: 12px;
    }

    .rp-step-title {
        color: #FFFFFF;
        font-size: 17px;
        font-weight: 800;
        margin-bottom: 9px;
    }

    .rp-step-text {
        color: #B8CBE0;
        font-size: 13px;
        line-height: 1.7;
    }

    .rp-method-card {
        background: #15243A;
        border: 1px solid #34516F;
        border-top: 3px solid #13D6C0;
        border-radius: 15px;
        padding: 18px;
        min-height: 110px;
        margin-bottom: 12px;
    }

    .rp-method-title {
        color: #48E4D0;
        font-size: 17px;
        font-weight: 800;
        margin-bottom: 8px;
    }

    .rp-section-label {
        color: #13D6C0;
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 1.5px;
        text-transform: uppercase;
        margin-bottom: 7px;
    }

    .rp-risk-box {
        background: linear-gradient(120deg, #123B43, #173B55);
        border: 1px solid #13BFAE;
        border-radius: 14px;
        padding: 22px;
        margin: 20px 0;
    }

    .rp-risk-title {
        color: #48E4D0;
        font-size: 17px;
        font-weight: 800;
        margin-bottom: 8px;
    }

    .rp-risk-text {
        color: #E0F0F5;
        line-height: 1.7;
        font-size: 14px;
    }

    .rp-warning-box {
        background: #2A2730;
        border: 1px solid #A97935;
        border-left: 4px solid #F5A623;
        border-radius: 12px;
        padding: 20px;
        color: #F3E8D4;
        line-height: 1.8;
        margin-top: 12px;
    }

    .rp-divider {
        height: 1px;
        background: linear-gradient(90deg, #13D6C0, #294663, transparent);
        margin: 28px 0;
    }
    </style>
    """, unsafe_allow_html=True)

    # ===== 1. HERO =====
    st.markdown(f"""
    <div class="rp-home-hero">
        <div class="rp-home-tag">FINANCIAL INTELLIGENCE · RISK ANALYTICS</div>
        <div class="rp-home-title">🛡️ {cfg.APP_TITLE}</div>
        <div class="rp-home-subtitle">{cfg.APP_SUBTITLE}</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div class="rp-home-description">
        RiskPilot est une solution d'analyse financière prédictive destinée
        à <b>anticiper les difficultés des entreprises</b>.
        Elle analyse les états financiers, détecte les signaux annonciateurs
        de difficultés, estime une probabilité de défaut et propose des
        <b>actions préventives hiérarchisées et chiffrées</b>.
    </div>
    """, unsafe_allow_html=True)

    # ===== 2. PARCOURS D'ANALYSE =====
    st.markdown("""
    <div class="rp-section-label">01 — PROCESSUS D'ANALYSE</div>
    <h2 style="color:#FFFFFF; margin-top:4px;">
        Comment fonctionne RiskPilot ?
    </h2>
    """, unsafe_allow_html=True)

    etapes = [
        ("01", "📥 Saisir ou importer",
         "Formulaire guidé, import CSV/Excel ou jeu de démonstration en un clic."),
        ("02", "📊 Diagnostiquer",
         "Ratios de liquidité, structure, rentabilité, gestion, croissance et comparaison sectorielle."),
        ("03", "🎯 Noter le risque",
         "Score de 0 à 100, classe A à E et probabilité de défaut combinant trois moteurs."),
        ("04", "🔮 Anticiper",
         "Projection à 5 ans sous trois scénarios, avec détection de la première rupture.")
    ]

    cols = st.columns(4)

    for i, (numero, titre, description) in enumerate(etapes):
        with cols[i]:
            st.markdown(f"""
            <div class="rp-step-card">
                <div class="rp-step-number">{numero}</div>
                <div class="rp-step-title">{titre}</div>
                <div class="rp-step-text">{description}</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown('<div class="rp-divider"></div>',
                unsafe_allow_html=True)

    # ===== 3. METHODOLOGIE =====
    st.markdown("""
    <div class="rp-section-label">02 — MÉTHODOLOGIE</div>
    <h2 style="color:#FFFFFF;">Les trois moteurs de notation</h2>
    <p style="color:#AFC2D9;">
        Une approche complémentaire combinant analyse financière,
        modèle académique et intelligence artificielle.
    </p>
    """, unsafe_allow_html=True)

    g1, g2, g3 = st.columns(3)

    with g1:
        with st.container(border=True):
            st.markdown("""
            <div class="rp-method-card">
                <div class="rp-method-title">🧮 Score expert</div>
                <p style="color:#B8CBE0;">
                    Évaluation financière fondée sur des ratios,
                    des seuils explicites et des pondérations
                    par dimension.
                </p>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("##### Pondération des dimensions")

            st.markdown(
                "| Dimension | Poids |\n|---|---|\n" +
                "\n".join(
                    f"| {cfg.DIMENSIONS[k]['icon']} "
                    f"{cfg.DIMENSIONS[k]['label']} "
                    f"| {cfg.DIMENSIONS[k]['weight']:.0%} |"
                    for k in cfg.DIMENSIONS
                )
            )

            st.caption(
                "Des malus sont appliqués aux signaux faibles : "
                "incidents bancaires, retards de salaires, pertes "
                "récurrentes, dépendance client et contentieux."
            )

    with g2:
        with st.container(border=True):
            st.markdown("""
            <div class="rp-method-card">
                <div class="rp-method-title">📐 Altman Z'-Score</div>
                <p style="color:#B8CBE0;">
                    Modèle académique de référence pour l'évaluation
                    du risque de défaillance.
                </p>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("##### Formule du modèle")

            st.latex(
                r"Z'=0.717X_1+0.847X_2+3.107X_3"
                r"+0.420X_4+0.998X_5"
            )

            st.markdown("""
            **Interprétation :**

            - 🟢 Z' > 2,90 : zone saine
            - 🟠 1,23 à 2,90 : zone grise
            - 🔴 Z' < 1,23 : zone de détresse
            """)

            st.caption(
                "Le Z''-Score (services / marchés émergents) "
                "est également calculé."
            )

    with g3:
        with st.container(border=True):
            st.markdown("""
            <div class="rp-method-card">
                <div class="rp-method-title">🧠 Machine Learning</div>
                <p style="color:#B8CBE0;">
                    Estimation de la probabilité de défaut à partir
                    de variables financières.
                </p>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("##### Modèles utilisés")

            st.markdown("""
            - Régression logistique
            - Forêt aléatoire de contrôle
            - 19 variables financières
            """)

            st.caption(
                "Le modèle utilise par défaut des données "
                "synthétiques de démonstration. Importez un "
                "historique réel pour le réentraîner."
            )

    # ===== 4. PROBABILITE DE DEFAUT =====
    pd_weights = " · ".join(
        f"{k} : {v:.0%}"
        for k, v in cfg.ENGINE_WEIGHTS.items()
    )

    st.markdown(f"""
    <div class="rp-risk-box">
        <div class="rp-risk-title">
            ⚡ Probabilité de défaut combinée
        </div>
        <div class="rp-risk-text">
            La probabilité de défaut est calculée par une moyenne
            pondérée des trois moteurs : <b>{pd_weights}</b>.
            Les moteurs indisponibles sont automatiquement
            redistribués. Le score expert reste toujours calculé.
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="rp-divider"></div>',
                unsafe_allow_html=True)

    # ===== 5. VIGILANCE METHODOLOGIQUE =====
    st.markdown("""
    <div class="rp-section-label">03 — ENVIRONNEMENT ET VIGILANCE</div>
    <h2 style="color:#FFFFFF;">Points de vigilance méthodologiques</h2>

    <div class="rp-warning-box">
        <b>⚠️ Prévention des difficultés des entreprises au Maroc</b>
        <br><br>
        Le dispositif marocain de prévention des difficultés des
        entreprises (Livre V du Code de commerce : prévention interne,
        prévention externe et sauvegarde), ainsi que l'accompagnement
        bancaire et les dispositifs de garantie et de financement tels
        que Tamwilcom, doivent être mobilisés dès les premiers signaux,
        en lien avec votre expert-comptable, votre conseil et vos
        partenaires financiers.
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div style="text-align:center; padding:25px 0 5px 0;
                color:#7188A4; font-size:12px;">
        RISKPILOT · FINANCIAL RISK INTELLIGENCE
        <br>
        Anticiper aujourd'hui pour sécuriser demain.
    </div>
    """, unsafe_allow_html=True)

# --------------------------------------------------------------------------- #
# Page : saisie des données
# --------------------------------------------------------------------------- #

def _widget_champ(f, donnees: dict) -> Any:
    cle = f"input_{f.key}"
    valeur = donnees.get(f.key, f.default)

    if f.kind == "bool":
        return st.checkbox(f.label, value=bool(valeur), help=f.help, key=cle)
    if f.kind == "percent":
        return st.number_input(
            f.label + " (%)", value=float(num(valeur, 0.0)) * 100.0,
            step=0.5, format="%.2f", help=f.help, key=cle,
        ) / 100.0
    if f.kind == "count":
        return st.number_input(
            f.label, value=int(num(valeur, 0.0)), step=1, format="%d",
            min_value=0, help=f.help, key=cle,
        )
    return st.number_input(
        f.label, value=float(num(valeur, 0.0)),
        step=10_000.0, format="%.0f", help=f.help, key=cle,
    )


def page_saisie() -> None:
    st.title("📝 Saisie des données")
    onglets = st.tabs(["✍️ Formulaire", "📤 Import de fichier",
                       "📚 Historique des exercices", "🎯 Jeux de démonstration"])

    # -------------------------------- formulaire ---------------------------- #
    with onglets[0]:
        donnees = dict(st.session_state["donnees"])
        st.caption(
            "Tous les montants sont exprimés dans la devise choisie, hors taxes. "
            "Les produits financiers et le résultat exceptionnel sont réputés "
            "nuls : le résultat net est calculé automatiquement."
        )
        with st.form("formulaire_saisie", border=True):
            soumis: dict[str, Any] = {}

            for groupe in cfg.GROUPS:
                champs = [f for f in cfg.FIELDS if f.group == groupe]
                if groupe == "Signaux faibles (qualitatif)":
                    st.markdown(f"##### {groupe}")
                    st.caption(
                        "Ces éléments qualitatifs sont souvent les premiers "
                        "indicateurs d'alerte : ils n'apparaissent pas dans les "
                        "ratios mais pèsent fortement dans le score."
                    )
                    champs_numeriques = [f for f in champs if f.kind != "bool"]
                    champs_booleens = [f for f in champs if f.kind == "bool"]
                    cols = st.columns(3)
                    for i, f in enumerate(champs_numeriques):
                        with cols[i % 3]:
                            soumis[f.key] = _widget_champ(f, donnees)
                    cols_b = st.columns(3)
                    for i, f in enumerate(champs_booleens):
                        with cols_b[i % 3]:
                            soumis[f.key] = _widget_champ(f, donnees)
                    continue

                st.markdown(f"##### {groupe}")
                cols = st.columns(4)
                for i, f in enumerate(champs):
                    with cols[i % 4]:
                        soumis[f.key] = _widget_champ(f, donnees)

            valide = st.form_submit_button("✅ Enregistrer et analyser",
                                           type="primary",
                                           width="stretch")

        if valide:
            st.session_state["donnees"] = soumis
            st.success("Données enregistrées. L'analyse est mise à jour.")
            st.rerun()

        controles = io_utils.controler_donnees(st.session_state["donnees"])
        if controles:
            st.markdown("##### Contrôles de cohérence")
            for c in controles:
                niveau = c["niveau"]
                if niveau == "critique":
                    st.error(c["message"])
                elif niveau in ("eleve", "moyen"):
                    st.warning(c["message"])
                else:
                    st.info(c["message"])

    # ---------------------------------- import ------------------------------ #
    with onglets[1]:
        st.markdown(
            "Importez un fichier **CSV** ou **Excel** au format attendu. "
            "Les colonnes sont reconnues par leur libellé français ou par leur "
            "code technique ; accents, séparateurs (`,` `;` `tabulation`) et "
            "nombres au format français (`1 234,56`) sont gérés."
        )
        col_a, col_b = st.columns([2, 1])
        with col_b:
            st.download_button(
                "⬇️ Modèle de fichier (CSV)",
                data=io_utils.csv_bytes(io_utils.modele_fichier(2)),
                file_name="modele_saisie_riskpilot.csv",
                mime="text/csv",
                width="stretch",
            )
            st.download_button(
                "⬇️ Exemple complet (CSV)",
                data=io_utils.csv_bytes(io_utils.modele_fichier_complet()),
                file_name="exemple_riskpilot.csv",
                mime="text/csv",
                width="stretch",
            )
        with col_a:
            fichier = st.file_uploader(
                "Fichier de données financières",
                type=["csv", "txt", "xlsx", "xls", "xlsm"],
                help="Une ligne = un exercice. Ajoutez une colonne « Entreprise » "
                     "pour analyser plusieurs sociétés.",
            )

        if fichier is not None:
            try:
                df = io_utils.lire_fichier(fichier.name, fichier.getvalue())
            except Exception as exc:
                st.error(f"Lecture impossible : {exc}")
                df = pd.DataFrame()

            if not df.empty:
                inconnues = df.attrs.get("colonnes_inconnues", [])
                if inconnues:
                    st.info("Colonnes ignorées (non reconnues) : "
                            + ", ".join(str(c) for c in inconnues))
                reconnues = [c for c in df.columns if c in cfg.FIELD_BY_KEY]
                st.success(
                    f"{len(df)} ligne(s) lue(s), {len(reconnues)} champ(s) "
                    "comptable(s) reconnu(s)."
                )
                st.dataframe(df.head(20), width="stretch", height=240)

                # sélection de la ligne à analyser
                df_travail = df.reset_index(drop=True)
                libelles = []
                for i, row in df_travail.iterrows():
                    nom = str(row.get("entreprise", "Entreprise")) \
                        if "entreprise" in df_travail.columns else "Entreprise"
                    annee = int(num(row.get("annee"), 0))
                    libelles.append(f"{i} — {nom} · exercice {annee}")
                choix = st.selectbox("Ligne à charger dans l'analyse", libelles)

                col1, col2 = st.columns(2)
                with col1:
                    if st.button("📥 Charger cette ligne", type="primary",
                                 width="stretch"):
                        i = int(choix.split(" — ")[0])
                        ligne = df_travail.loc[i].to_dict()
                        nom = ligne.get("entreprise")
                        secteur = ligne.get("secteur")
                        # historique : toutes les autres années disponibles
                        autres = df_travail.drop(index=i)
                        if "entreprise" in df_travail.columns and nom:
                            autres = autres[
                                autres["entreprise"].astype(str) == str(nom)
                            ]
                        st.session_state["historique"] = autres.reset_index(drop=True)
                        charger_donnees(ligne,
                                        nom=str(nom) if nom else None,
                                        secteur=str(secteur) if secteur else None)
                with col2:
                    if st.button("🏢 Charger tout le fichier comme portefeuille",
                                 width="stretch"):
                        st.session_state["portefeuille"] = df_travail
                        st.success(
                            "Portefeuille chargé : ouvrez la page « Portefeuille "
                            "multi-entreprises »."
                        )

    # -------------------------------- historique ---------------------------- #
    with onglets[2]:
        st.markdown(
            "Renseignez les exercices antérieurs pour calculer la **croissance du "
            "chiffre d'affaires** et afficher les **tendances**. "
            "Une ligne = un exercice."
        )
        colonnes = [f for f in cfg.FIELDS
                    if f.kind != "bool" and f.key != "effectif"]
        pourcents = [f.label for f in colonnes if f.kind == "percent"]

        base = st.session_state["historique"]
        if base.empty:
            modele = pd.DataFrame([
                {f.label: (0.0 if f.kind in ("currency", "percent") else 0)
                 for f in colonnes}
            ])
        else:
            libelles = io_utils.renommer_libelles(base)
            modele = pd.DataFrame(index=libelles.index)
            for f in colonnes:
                modele[f.label] = (libelles[f.label] if f.label in libelles.columns
                                   else (0.0 if f.kind in ("currency", "percent") else 0))
            # les taux sont affichés en pourcentage pour rester lisibles
            for label in pourcents:
                modele[label] = modele[label].astype(float) * 100.0

        edite = st.data_editor(
            modele,
            num_rows="dynamic",
            width="stretch",
            height=320,
            key="editeur_historique",
            column_config={
                f.label: st.column_config.NumberColumn(
                    f.label + (" (%)" if f.kind == "percent" else ""),
                    help=f.help,
                    format="%.2f" if f.kind == "percent" else "%.0f",
                )
                for f in colonnes
            },
        )

        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("💾 Enregistrer l'historique", type="primary",
                         width="stretch"):
                if edite.empty:
                    st.session_state["historique"] = pd.DataFrame()
                else:
                    propre = io_utils.renommer_cles(edite)
                    # les taux ont été saisis en pourcentage dans l'éditeur
                    for f in colonnes:
                        if f.kind == "percent" and f.key in propre.columns:
                            propre[f.key] = pd.to_numeric(
                                propre[f.key], errors="coerce"
                            ).fillna(0.0) / 100.0
                    propre = propre[propre["annee"] > 0]
                    st.session_state["historique"] = propre.reset_index(drop=True)
                st.success("Historique enregistré.")
                st.rerun()
        with col2:
            if st.button("♻️ Initialiser avec l'exercice courant",
                         width="stretch"):
                courant = dict(st.session_state["donnees"])
                courant["annee"] = int(num(courant.get("annee"), 2025)) - 1
                st.session_state["historique"] = pd.DataFrame([courant])
                st.success("Ligne initialisée : ajustez les montants puis "
                           "enregistrez.")
                st.rerun()

        if not st.session_state["historique"].empty:
            hist = st.session_state["historique"]
            st.markdown("##### Tendances historiques")
            agg_hist = []
            for _, row in hist.sort_values("annee").iterrows():
                d = row.to_dict()
                a = compute_aggregates(d)
                agg_hist.append({
                    "annee": int(num(d.get("annee"))),
                    "chiffre_affaires": a["chiffre_affaires"],
                    "ebe": a["ebe"],
                    "resultat_net": a["resultat_net"],
                    "capitaux_propres": a["capitaux_propres"],
                    "tresorerie": a["tresorerie"],
                    "total_actif": a["total_actif"],
                })
            courant = st.session_state["donnees"]
            a = compute_aggregates(courant)
            agg_hist.append({
                "annee": int(num(courant.get("annee"))),
                "chiffre_affaires": a["chiffre_affaires"],
                "ebe": a["ebe"],
                "resultat_net": a["resultat_net"],
                "capitaux_propres": a["capitaux_propres"],
                "tresorerie": a["tresorerie"],
                "total_actif": a["total_actif"],
            })
            df_hist = pd.DataFrame(agg_hist).drop_duplicates("annee", keep="last") \
                .sort_values("annee")
            c1, c2 = st.columns(2)
            with c1:
                st.plotly_chart(
                    charts.indicator_evolution(df_hist, "chiffre_affaires",
                                               "Chiffre d'affaires"),
                    width="stretch",
                )
            with c2:
                st.plotly_chart(
                    charts.indicator_evolution(df_hist, "ebe", "EBE"),
                    width="stretch",
                )
            st.plotly_chart(
                charts.indicator_evolution(df_hist, "tresorerie", "Trésorerie"),
                width="stretch",
            )

    # ------------------------------ démonstration --------------------------- #
    with onglets[3]:
        st.markdown(
            "Chargez instantanément un cas fictif complet (dernier exercice "
            "connu). Trois profils sont proposés, du plus sain au plus dégradé."
        )
        demo = io_utils.exemple_portefeuille()
        derniers = demo.sort_values("annee").groupby("entreprise").tail(1)
        for _, row in derniers.iterrows():
            nom = row["entreprise"]
            secteur = row["secteur"]
            donnees = row.to_dict()
            a = compute_aggregates(donnees)
            ratios = compute_ratios(donnees)
            res = compute_score(donnees, ratios=ratios)
            cols = st.columns([3, 2, 2, 2])
            with cols[0]:
                st.markdown(f"**{nom}**")
                st.caption(secteur)
            with cols[1]:
                st.markdown(badge(f"Classe {res.grade} — {res.cls['label']}",
                                  res.cls["color"]), unsafe_allow_html=True)
            with cols[2]:
                st.metric("Score", f"{res.score:.1f}/100")
            with cols[3]:
                if st.button("📥 Analyser", key=f"demo_{nom}",
                             width="stretch"):
                    charger_donnees(donnees, nom=nom, secteur=secteur)
            st.divider()


# --------------------------------------------------------------------------- #
# Page : diagnostic financier
# --------------------------------------------------------------------------- #


def page_diagnostic(analyse_courante: dict) -> None:

    agg = analyse_courante["aggregates"]
    ratios = analyse_courante["ratios"]
    donnees = analyse_courante["donnees"]
    result = analyse_courante["result"]

    # ===== HEADER DU DIAGNOSTIC =====
    st.markdown("""
    <div style="
        background:linear-gradient(120deg,#142B46,#075E68);
        border:1px solid #267C88;
        border-radius:18px;
        padding:24px 28px;
        margin-bottom:20px;">
        <div style="color:#48E4D0;font-size:12px;
                    font-weight:800;letter-spacing:2px;">
            RISKPILOT · FINANCIAL INTELLIGENCE
        </div>
        <h1 style="color:white;margin:10px 0 5px 0;">
            📊 Diagnostic financier
        </h1>
        <p style="color:#C9E8F0;margin:0;">
            Vue globale de la santé financière de l'entreprise
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown(
        f"**🏢 {st.session_state['entreprise']}**"
        f"　|　 Secteur : {st.session_state['secteur']}"
        f"　|　 Exercice : {int(num(donnees.get('annee')))}"
        f"　|　 Devise : {st.session_state['devise']}"
    )

    st.divider()

    # ===== INDICATEURS FINANCIERS =====
    st.markdown("""
    <div style="color:#48E4D0;font-size:12px;
                font-weight:800;letter-spacing:1.5px;">
        01 — PERFORMANCE FINANCIÈRE
    </div>
    <h3 style="color:white;">Indicateurs clés de performance</h3>
    """, unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        st.metric("💰 Chiffre d'affaires", m(agg["chiffre_affaires"]))

    with c2:
        st.metric(
            "📈 EBE",
            m(agg["ebe"]),
            delta=f"{num(ratios.get('marge_ebe')):.1%} du CA"
            if is_number(ratios.get("marge_ebe")) else None
        )

    with c3:
        st.metric("💵 Résultat net", m(agg["resultat_net"]))

    with c4:
        st.metric("🏦 Capitaux propres", m(agg["capitaux_propres"]))

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        st.metric(
            "💧 Trésorerie",
            m(agg["tresorerie"]),
            delta=f"{num(ratios.get('tresorerie_jours_ca')):.0f} j de CA"
            if is_number(ratios.get("tresorerie_jours_ca")) else None
        )

    with c2:
        st.metric("📊 Total bilan", m(agg["total_actif"]))

    with c3:
        st.metric("🔗 Dettes financières", m(agg["dettes_financieres"]))

    with c4:
        st.metric(
            "📦 BFR",
            m(agg["bfr"]),
            delta=f"{num(ratios.get('bfr_jours_ca')):.0f} j de CA"
            if is_number(ratios.get("bfr_jours_ca")) else None,
            delta_color="inverse"
        )

    c1, c2 = st.columns(2)

    with c1:
        st.metric("⚖️ Fonds de roulement", m(agg["fonds_roulement"]))

    with c2:
        st.metric(
            "🛡️ Autonomie financière",
            f"{num(ratios.get('autonomie_financiere')):.1%}"
            if is_number(ratios.get("autonomie_financiere")) else "n.d."
        )

    st.markdown('<div style="height:12px;"></div>',
                unsafe_allow_html=True)

    # ===== ANALYSE DE COHERENCE =====

    # ------------------------------- cohérence ------------------------------ #
    ecart = agg["ecart_bilan"]
    if abs(ecart) > max(1000.0, 0.01 * max(abs(agg["total_actif"]), 1.0)):
        st.warning(
            f"⚠️ Le bilan saisi n'est pas équilibré : écart de {m(ecart)} entre "
            "l'actif et le passif. Ajustez les « autres passifs circulants » ou "
            "vérifiez les postes saisis pour fiabiliser l'analyse."
        )

    onglets = st.tabs(["🖼️ Vue d'ensemble", "📋 États financiers",
                       "📐 Ratios détaillés", "🔍 Analyse par ratio"])

    # ------------------------------ vue d'ensemble -------------------------- #
    with onglets[0]:
        c1, c2 = st.columns([1, 1])
        with c1:
            st.plotly_chart(charts.donuts_structure(agg), width="stretch")
        with c2:
            st.plotly_chart(charts.bar_bfr_composantes(agg),
                            width="stretch")
        st.plotly_chart(
            charts.radar_ratios_vs_benchmark(
                result.detail_frame(ratios),
                cfg.SECTOR_BENCHMARKS.get(st.session_state["secteur"], {}),
            ),
            width="stretch",
        )
        st.caption(
            "Le repère sectoriel est une médiane indicative destinée au "
            "positionnement ; adaptez-la à votre marché dans `src/config.py`."
        )

    # ---------------------------- états financiers -------------------------- #
    with onglets[1]:
        col_g, col_d = st.columns(2)

        with col_g:
            st.markdown("##### Compte de résultat (simplifié)")
            lignes = ["chiffre_affaires", "achats_consommes", "valeur_ajoutee",
                      "charges_personnel", "charges_externes", "impots_taxes",
                      "ebe", "dotations_amortissements", "resultat_exploitation",
                      "charges_financieres", "resultat_avant_impot", "impot",
                      "resultat_net", "caf"]
            libelles = {
                "chiffre_affaires": "Chiffre d'affaires",
                "achats_consommes": "− Achats consommés",
                "valeur_ajoutee": "= Valeur ajoutée",
                "charges_personnel": "− Charges de personnel",
                "charges_externes": "− Autres charges externes",
                "impots_taxes": "− Impôts et taxes",
                "ebe": "= EBE",
                "dotations_amortissements": "− Dotations aux amortissements",
                "resultat_exploitation": "= Résultat d'exploitation",
                "charges_financieres": "− Charges financières",
                "resultat_avant_impot": "= Résultat avant impôt",
                "impot": "− Impôt sur les sociétés",
                "resultat_net": "= Résultat net",
                "caf": "Capacité d'autofinancement",
            }
            df_cr = pd.DataFrame({
                "Poste": [libelles[k] for k in lignes],
                "Montant": [m(agg[k]) for k in lignes],
            })
            st.dataframe(df_cr, hide_index=True, width="stretch",
                         height=530)

        with col_d:
            st.markdown("##### Bilan (simplifié)")
            actif = ["immobilisations_nettes", "stocks", "creances_clients",
                     "autres_actifs_circulants", "tresorerie", "total_actif"]
            passif = ["capital_social", "reserves_report", "resultat_net",
                      "capitaux_propres", "dettes_financieres_lt",
                      "concours_bancaires", "dettes_fournisseurs",
                      "dettes_fiscales_sociales", "autres_passifs_circulants",
                      "total_passif"]
            lib_actif = {
                "immobilisations_nettes": "Actif immobilisé net",
                "stocks": "Stocks",
                "creances_clients": "Créances clients",
                "autres_actifs_circulants": "Autres actifs circulants",
                "tresorerie": "Trésorerie",
                "total_actif": "TOTAL ACTIF",
            }
            lib_passif = {
                "capital_social": "Capital social",
                "reserves_report": "Réserves et report à nouveau",
                "resultat_net": "Résultat de l'exercice",
                "capitaux_propres": "Total capitaux propres",
                "dettes_financieres_lt": "Dettes financières LT",
                "concours_bancaires": "Concours bancaires courants",
                "dettes_fournisseurs": "Dettes fournisseurs",
                "dettes_fiscales_sociales": "Dettes fiscales et sociales",
                "autres_passifs_circulants": "Autres passifs circulants",
                "total_passif": "TOTAL PASSIF",
            }
            df_bilan = pd.DataFrame({
                "Actif": [lib_actif[k] for k in actif] + [""] * len(passif),
                "Montant actif": [m(agg[k]) for k in actif] + [""] * len(passif),
                "Passif": [""] * len(actif) + [lib_passif[k] for k in passif],
                "Montant passif": [""] * len(actif) + [m(agg[k]) for k in passif],
            })
            st.dataframe(df_bilan, hide_index=True, width="stretch",
                         height=460)
            if is_number(agg.get("ecart_bilan")):
                st.caption(f"Écart actif − passif : {m(agg['ecart_bilan'])}")

    # ------------------------------ ratios détaillés ------------------------ #
    with onglets[2]:
        detail = result.detail_frame(ratios)
        detail = detail.drop(columns=["Lecture"])
        st.dataframe(
            detail,
            hide_index=True,
            width="stretch",
            height=620,
            column_config={
                "Note /100": st.column_config.ProgressColumn(
                    "Note /100", min_value=0, max_value=100, format="%.0f"
                ),
                "Poids": st.column_config.NumberColumn("Poids", format="%.1f"),
                "Valeur": st.column_config.NumberColumn("Valeur", format="%.3f"),
                "Référence marché": st.column_config.NumberColumn(
                    "Référence marché", format="%.3f"
                ),
                "Unité": st.column_config.TextColumn("Unité", width="small"),
            },
        )
        st.caption(
            "Les ratios non calculables (dénominateur nul) apparaissent vides et "
            "sont exclus du score, dont les pondérations sont renormalisées."
        )

    # ----------------------------- analyse par ratio ------------------------ #
    with onglets[3]:
        detail = result.detail_frame(ratios).dropna(subset=["Note /100"])
        if detail.empty:
            st.info("Aucun ratio calculable avec les données saisies.")
        else:
            options = {f"{row['Ratio']} — note {row['Note /100']:.0f}/100": row["Code"]
                       for _, row in detail.iterrows()}
            choix = st.selectbox("Choisir un ratio", list(options.keys()))
            code = options[choix]
            spec = cfg.RATIO_BY_KEY[code]
            valeur = ratios.get(code)
            note = result.ratio_scores.get(code)
            ref = cfg.SECTOR_BENCHMARKS.get(st.session_state["secteur"], {}).get(
                code, spec.benchmark
            )

            c1, c2, c3 = st.columns(3)
            c1.metric("Valeur constatée", formater_valeur(valeur, spec.unit))
            c2.metric("Note", f"{note:.0f}/100" if note is not None else "n.d.")
            if is_number(ref):
                ecart_txt, _ = libelle_ecart(valeur, ref, spec.unit,
                                            spec.higher_is_better)
                c3.metric("Référence marché", formater_valeur(ref, spec.unit),
                          delta=ecart_txt,
                          delta_color="normal" if spec.higher_is_better
                          else "inverse")

            st.markdown(f"**Lecture** : {spec.help}")
            st.markdown(
                f"**Sens d'amélioration** : "
                + ("valeur à augmenter" if spec.higher_is_better
                   else "valeur à réduire")
            )

            # graphique des seuils de notation
            import plotly.graph_objects as go
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=[b[0] for b in spec.bands],
                y=[b[1] for b in spec.bands],
                mode="lines+markers", name="Barème de notation",
                line=dict(color="#1F4E79", width=3),
                marker=dict(size=8),
                hovertemplate="Seuil %{x}<br>Note %{y:.0f}<extra></extra>",
            ))
            if is_number(valeur):
                fig.add_vline(x=float(valeur), line=dict(color="#B3261E",
                                                        dash="dash", width=2),
                              annotation_text=f"Valeur constatée "
                                              f"{formater_valeur(valeur, spec.unit)}",
                              annotation_position="top")
            fig.update_layout(
                height=340, margin=dict(l=40, r=30, t=60, b=40),
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(title=f"Valeur du ratio ({spec.unit})",
                           gridcolor="rgba(120,130,150,.18)"),
                yaxis=dict(title="Note attribuée", range=[0, 105],
                           gridcolor="rgba(120,130,150,.18)"),
                title=dict(text=f"<b>Barème — {spec.label}</b>", font=dict(size=15)),
            )
            st.plotly_chart(fig, width="stretch")

            with st.expander("Formulation du ratio"):
                formules = {
                    "liquidite_generale": "Actif circulant / Passif circulant",
                    "liquidite_immediate": "(Créances clients + Trésorerie) / Passif circulant",
                    "tresorerie_jours_ca": "Trésorerie / Chiffre d'affaires × 365",
                    "bfr_jours_ca": "BFR / Chiffre d'affaires × 365",
                    "autonomie_financiere": "Capitaux propres / Total bilan",
                    "levier_dettes_fin_cp": "Dettes financières / Capitaux propres",
                    "capacite_remboursement": "Dettes financières / EBE",
                    "poids_dettes_financieres": "Dettes financières / Total passif",
                    "marge_ebe": "EBE / Chiffre d'affaires",
                    "marge_nette": "Résultat net / Chiffre d'affaires",
                    "roe": "Résultat net / Capitaux propres",
                    "roce": "Résultat d'exploitation / (Capitaux propres + Dettes financières)",
                    "dso": "Créances clients / CA × 365",
                    "dio": "Stocks / Achats consommés × 365",
                    "dpo": "Dettes fournisseurs / Achats consommés × 365",
                    "cycle_conversion": "DSO + DIO − DPO",
                    "rotation_actif": "Chiffre d'affaires / Total actif",
                    "croissance_ca": "(CA − CA n−1) / CA n−1",
                    "ca_par_salarie": "Chiffre d'affaires / Effectif",
                }
                st.code(formules.get(code, "—"))


# --------------------------------------------------------------------------- #
# Page : score de risque et alertes
# --------------------------------------------------------------------------- #
def _synthese_dirigeant_3_phrases(
    entreprise: str,
    secteur: str,
    devise_label: str,
    annee: int,
    analyse_courante: dict,
) -> str:
    """Résume le diagnostic en 3 phrases simples pour un dirigeant."""
    result = analyse_courante["result"]
    cls = result.cls
    pd_comb = analyse_courante["pd_combinee"] or result.pd_expert
    raw_alertes = analyse_courante.get("alertes")
    if isinstance(raw_alertes, pd.DataFrame):
        alertes_brutes = [] if raw_alertes.empty else raw_alertes.to_dict("records")
    elif raw_alertes is None:
        alertes_brutes = []
    else:
        alertes_brutes = list(raw_alertes)
    nb_alertes = len(alertes_brutes)

    phrase_1 = (
        f"Pour l'exercice {annee}, {entreprise} ({secteur}) affiche un score "
        f"de {result.score:.1f}/100 (Classe {cls['code']} — {cls['label']}) "
        f"avec une probabilité de défaut combinée de {pd_comb:.1%}."
    )

    if nb_alertes == 0:
        phrase_2 = (
            "Aucun signal d'alerte critique n'a été détecté sur les ratios "
            "et indicateurs qualitatifs évalués."
        )
    else:
        libelles = [
            str(a.get("label") or a.get("titre") or a.get("message") or "")
            for a in alertes_brutes[:2]
            if (a.get("label") or a.get("titre") or a.get("message"))
        ]
        resume_alertes = (
            " et ".join(libelles)
            if libelles
            else "des points de vigilance financiers"
        )
        phrase_2 = (
            f"{nb_alertes} alerte(s) ressortent sur le diagnostic, notamment "
            f"autour de {resume_alertes} (montants en {devise_label})."
        )

    if result.score >= 70:
        phrase_3 = (
            "La situation est globalement saine : gardez un pilotage régulier "
            "de la trésorerie et du besoin en fonds de roulement pour "
            "consolider cette position."
        )
    elif result.score >= 45:
        phrase_3 = (
            "Une vigilance active est conseillée : sécurisez votre trésorerie à "
            "court terme, maîtrisez les délais clients/fournisseurs et "
            "activez les actions préventives ciblées."
        )
    else:
        phrase_3 = (
            "Une action rapide s'impose : engagez sans délai des mesures de "
            "préservation de trésorerie et rapprochez-vous de votre "
            "expert-comptable, de votre banque ou des dispositifs marocains "
            "d'appui (Livre V du Code de commerce / Tamwilcom)."
        )

    return f"{phrase_1} {phrase_2} {phrase_3}"


def _rapport_html_bytes(
    entreprise: str,
    secteur: str,
    devise_label: str,
    annee: int,
    synthese: str,
    analyse_courante: dict,
) -> bytes:
    """Génère un rapport HTML autonome (imprimable en PDF via Ctrl+P)."""
    result = analyse_courante["result"]
    cls = result.cls
    agg = analyse_courante["aggregates"]
    ratios = analyse_courante["ratios"]
    altman = analyse_courante["altman"]
    alertes_affiches = scoring.alerts_for_display(
        analyse_courante.get("alertes") or []
    )
    pd_comb = analyse_courante["pd_combinee"] or result.pd_expert

    lignes_ratios = "".join(
        f"<tr><td>{k}</td><td>{v:.4f}</td></tr>"
        for k, v in ratios.items()
        if is_number(v)
    )
    lignes_alertes = "".join(
        f"<li><b>{a.get('label', 'Alerte')} :</b> {a.get('message', '')}</li>"
        for a in alertes_affiches
    ) or "<li>Aucune alerte détectée.</li>"

    z_txt = (
        f"{float(altman['z_prime']):.2f}"
        if is_number(altman.get("z_prime"))
        else "n.d."
    )

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Rapport RiskPilot — {entreprise}</title>
<style>
  body {{ font-family: Arial, sans-serif; color: #0F172A; margin: 28px; }}
  h1 {{ color: #0F172A; border-bottom: 2px solid #1E3A8A; padding-bottom: 8px; }}
  h2 {{ color: #1E3A8A; margin-top: 22px; }}
  .box {{ background: #F8FAFC; border-left: 4px solid #1E3A8A; padding: 14px 18px; border-radius: 6px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
  th, td {{ border: 1px solid #CBD5E1; padding: 8px 10px; text-align: left; font-size: 13px; }}
  th {{ background: #0F172A; color: #FFFFFF; }}
</style>
</head>
<body>
  <h1>Rapport RiskPilot — {entreprise}</h1>
  <p><b>Secteur :</b> {secteur} · <b>Exercice :</b> {annee} · <b>Devise :</b> {devise_label}</p>
  <h2>Synthèse en langage clair</h2>
  <div class="box"><p>{synthese}</p></div>
  <h2>Scores et probabilité de défaut</h2>
  <p><b>Score expert :</b> {result.score:.1f}/100 (Classe {cls['code']} — {cls['label']}) · "
     f"<b>Altman Z'-Score :</b> {z_txt} · "
     f"<b>PD combinée :</b> {pd_comb:.1%}</p>
  <h2>Alertes</h2>
  <ul>{lignes_alertes}</ul>
  <h2>Principaux agrégats</h2>
  <p><b>Chiffre d'affaires :</b> {agg.get('chiffre_affaires', 0):,.0f} · "
     f"<b>EBE :</b> {agg.get('ebe', 0):,.0f} · "
     f"<b>Résultat net :</b> {agg.get('resultat_net', 0):,.0f}</p>
  <h2>Ratios calculés</h2>
  <table>
    <thead><tr><th>Ratio</th><th>Valeur</th></tr></thead>
    <tbody>{lignes_ratios}</tbody>
  </table>
</body>
</html>"""
    return html.encode("utf-8")



def _rapport_excel_bytes(
    entreprise: str,
    secteur: str,
    devise_label: str,
    annee: int,
    synthese: str,
    analyse_courante: dict,
) -> bytes:
    """Génère un classeur Excel (.xlsx) avec synthèse, ratios et alertes."""
    result = analyse_courante["result"]
    cls = result.cls
    pd_comb = analyse_courante["pd_combinee"] or result.pd_expert

    alertes_affiches = scoring.alerts_for_display(
        analyse_courante.get("alertes")
        if analyse_courante.get("alertes") is not None else []
    )

    buffer = io.BytesIO()

    df_synthese = pd.DataFrame([
        {"Champ": "Entreprise", "Valeur": entreprise},
        {"Champ": "Secteur", "Valeur": secteur},
        {"Champ": "Exercice", "Valeur": annee},
        {"Champ": "Devise", "Valeur": devise_label},
        {"Champ": "Score expert (/100)", "Valeur": round(float(result.score), 2)},
        {"Champ": "Classe", "Valeur": f"{cls['code']} — {cls['label']}"},
        {"Champ": "PD combinée", "Valeur": round(float(pd_comb), 4)},
        {"Champ": "Synthèse dirigeant", "Valeur": synthese},
    ])

    df_ratios = pd.DataFrame([
        {"Ratio": k, "Valeur": float(v)}
        for k, v in analyse_courante["ratios"].items()
        if is_number(v)
    ])

    df_alertes = pd.DataFrame([
        {
            "Alerte": a.get("label", "Alerte"),
            "Détail": a.get("message", ""),
        }
        for a in alertes_affiches
    ])

    if df_alertes.empty:
        df_alertes = pd.DataFrame([
            {
                "Alerte": "Aucune alerte",
                "Détail": "Aucun franchissement de seuil détecté."
            }
        ])

    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df_synthese.to_excel(writer, sheet_name="Synthese", index=False)
        df_ratios.to_excel(writer, sheet_name="Ratios", index=False)
        df_alertes.to_excel(writer, sheet_name="Alertes", index=False)

    return buffer.getvalue()

def page_score(analyse_courante: dict) -> None:
    st.markdown("""
        <div class="rp-home-hero">
            <div class="rp-small">RISKPILOT · ANALYSE DU RISQUE</div>
            <h1>Score de risque & alertes</h1>
            <p>
                Évaluez la situation financière de l'entreprise,
                identifiez les facteurs de risque et anticipez
                les difficultés potentielles.
            </p>
        </div>
    """, unsafe_allow_html=True)

    result = analyse_courante["result"]
    ratios = analyse_courante["ratios"]
    agg = analyse_courante["aggregates"]
    altman = analyse_courante["altman"]
    cls = result.cls

    c1, c2, c3 = st.columns(3)
    with c1:
        st.plotly_chart(charts.gauge_score(result.score, cls),
                        width="stretch")
    with c2:
        st.plotly_chart(
            charts.gauge_pd(analyse_courante["pd_combinee"] or result.pd_expert,
                            analyse_courante["poids_pd"]),
            width="stretch",
        )
    with c3:
        st.plotly_chart(charts.gauge_altman(altman.get("z_prime")),
                        width="stretch")

    st.markdown(
        badge(f"Classe {cls['code']} — {cls['label']}", cls["color"])
        + f"&nbsp;&nbsp;<span class='rp-small'>{cls['comment']}</span>",
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Score global", f"{result.score:.1f}/100",
              delta=f"{result.score - result.score_before_penalties:+.1f} pts de malus"
              if result.penalties else "aucun malus")
    c2.metric("Score avant malus qualitatifs",
              f"{result.score_before_penalties:.1f}/100")
    c3.metric("Probabilité de défaut combinée",
              f"{(analyse_courante['pd_combinee'] or result.pd_expert):.1%}")
    c4.metric("Ratios exploitables",
              f"{result.rat_valid}/{result.rat_total}")

    annee_courante = int(num(analyse_courante.get("donnees", {}).get("annee")))
    entreprise_courante = str(st.session_state["entreprise"])
    secteur_courant = str(st.session_state["secteur"])
    devise_courante = str(st.session_state["devise"])

    synthese_3_phrases = _synthese_dirigeant_3_phrases(
        entreprise=entreprise_courante,
        secteur=secteur_courant,
        devise_label=devise_courante,
        annee=annee_courante,
        analyse_courante=analyse_courante,
    )

    st.markdown(
        f"""
        <div class='rp-card'>
            <h4>💬 Synthèse en langage clair</h4>
            <p>{synthese_3_phrases}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        st.download_button(
            "📊 Télécharger le rapport complet (Excel)",
            data=_rapport_excel_bytes(
                entreprise_courante,
                secteur_courant,
                devise_courante,
                annee_courante,
                synthese_3_phrases,
                analyse_courante,
            ),
            file_name=f"rapport_riskpilot_{annee_courante}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
    with col_exp2:
        st.download_button(
            "📄 Télécharger le rapport complet (HTML / PDF)",
            data=_rapport_html_bytes(
                entreprise_courante,
                secteur_courant,
                devise_courante,
                annee_courante,
                synthese_3_phrases,
                analyse_courante,
            ),
            file_name=f"rapport_riskpilot_{annee_courante}.html",
            mime="text/html",
            width="stretch",
        )

    onglets = st.tabs(["🧭 Profil de risque", "🚨 Alertes",
                       "🧮 Détail du score", "📐 Altman Z'-Score",
                       "🏭 Positionnement sectoriel"])

    # ------------------------------ profil de risque ------------------------ #
    with onglets[0]:
        c1, c2 = st.columns([1, 1])
        with c1:
            st.plotly_chart(charts.radar_dimensions(result.dimensions),
                            width="stretch")
        with c2:
            dimensions = pd.DataFrame({
                "Dimension": [f"{cfg.DIMENSIONS[k]['icon']} "
                              f"{cfg.DIMENSIONS[k]['label']}"
                              for k in cfg.DIMENSIONS],
                "Note /100": [result.dimensions.get(k) for k in cfg.DIMENSIONS],
                "Pondération": [f"{cfg.DIMENSIONS[k]['weight']:.0%}"
                                for k in cfg.DIMENSIONS],
            })
            st.dataframe(
                dimensions, hide_index=True, width="stretch",
                column_config={
                    "Note /100": st.column_config.ProgressColumn(
                        "Note /100", min_value=0, max_value=100, format="%.0f"
                    ),
                },
            )
            st.caption(
                "La note de chaque dimension est la moyenne pondérée des ratios "
                "qui la composent, sur 100."
            )
        st.plotly_chart(charts.bar_ratio_scores(result.detail_frame(ratios)),
                        width="stretch")

    # ---------------------------------- alertes ----------------------------- #
    with onglets[1]:
        alertes = scoring.alerts_for_display(analyse_courante["alertes"])
        if not alertes:
            st.success("✅ Aucun franchissement de seuil détecté sur les "
                       "indicateurs suivis.")
        else:
            for a in alertes:
                st.markdown(
                    f"<div class='rp-card rp-alerte' style='border-left-color:"
                    f"{a['color']}'><h4>{a['label']}</h4>"
                    f"<p>{a['message']}</p></div>",
                    unsafe_allow_html=True,
                )

        st.markdown("##### Malus qualitatifs appliqués au score")
        if result.penalties:
            df_pen = pd.DataFrame(result.penalties,
                                  columns=["Signal", "Malus (pts)", "Motif"])
            st.dataframe(df_pen, hide_index=True, width="stretch")
            st.caption(
                f"Total des malus : {sum(p[1] for p in result.penalties):.1f} points. "
                "Ces éléments qualitatifs sont souvent les premiers signaux "
                "d'alerte observés par les partenaires de l'entreprise."
            )
        else:
            st.info("Aucun signal faible qualitatif déclaré.")

    # ------------------------------- détail score ---------------------------- #
    with onglets[2]:
        detail = result.detail_frame(ratios)
        affichage = pd.DataFrame({
            "Dimension": detail["Dimension"],
            "Ratio": detail["Ratio"],
            "Valeur": [formater_valeur(v, u)
                       for v, u in zip(detail["Valeur"], detail["Unité"])],
            "Note /100": detail["Note /100"],
            "Poids": detail["Poids"],
            "Référence marché": [
                formater_valeur(r, u) if is_number(r) else "—"
                for r, u in zip(detail["Référence marché"], detail["Unité"])
            ],
        })
        st.dataframe(
            affichage, hide_index=True, width="stretch", height=560,
            column_config={
                "Note /100": st.column_config.ProgressColumn(
                    "Note /100", min_value=0, max_value=100, format="%.0f"
                ),
            },
        )
        c1, c2 = st.columns(2)
        with c1:
            st.download_button(
                "⬇️ Exporter la notation (CSV)",
                data=io_utils.csv_bytes(affichage),
                file_name="notation_ratios_riskpilot.csv",
                mime="text/csv",
                width="stretch",
            )
        with c2:
            synthese = pd.DataFrame({
                "Élément": ["Entreprise", "Secteur", "Exercice", "Score",
                            "Classe", "PD expert", "PD combinée", "Z' Altman"],
                "Valeur": [
                    st.session_state["entreprise"], st.session_state["secteur"],
                    int(num(analyse_courante["donnees"].get("annee"))),
                    f"{result.score:.1f}", f"{cls['code']} — {cls['label']}",
                    f"{result.pd_expert:.2%}",
                    f"{(analyse_courante['pd_combinee'] or result.pd_expert):.2%}",
                    f"{altman['z_prime']:.2f}" if is_number(altman.get("z_prime"))
                    else "n.d.",
                ],
            })
            st.download_button(
                "⬇️ Exporter la synthèse (CSV)",
                data=io_utils.csv_bytes(synthese),
                file_name="synthese_risque_riskpilot.csv",
                mime="text/csv",
                width="stretch",
            )

    # --------------------------------- altman ------------------------------- #
    with onglets[3]:
        if not is_number(altman.get("z_prime")):
            st.info("Le Z'-Score n'est pas calculable : vérifiez que les postes de "
                    "bilan (BFR, réserves, résultat d'exploitation, capitaux "
                    "propres, dettes) sont renseignés.")
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("Z'-Score (non cotées)",
                      f"{altman['z_prime']:.2f}",
                      delta=altman["zone"]["label"] if altman["zone"] else None)
            c2.metric("Z''-Score (services / émergents)",
                      f"{altman['z_double_prime']:.2f}"
                      if is_number(altman.get("z_double_prime")) else "n.d.")
            c3.metric("PD déduite de l'Altman",
                      f"{altman['pd']:.1%}" if is_number(altman.get("pd"))
                      else "n.d.")

            comp = pd.DataFrame([
                {"Composante": "X1 — BFR / total actif",
                 "Valeur": altman["components"]["X1"]},
                {"Composante": "X2 — Réserves / total actif",
                 "Valeur": altman["components"]["X2"]},
                {"Composante": "X3 — Résultat d'exploitation / total actif",
                 "Valeur": altman["components"]["X3"]},
                {"Composante": "X4 — Capitaux propres / total dettes",
                 "Valeur": altman["components"]["X4"]},
                {"Composante": "X5 — CA / total actif",
                 "Valeur": altman["components"]["X5"]},
            ])
            comp["Valeur"] = [round(v, 4) if is_number(v) else None
                              for v in comp["Valeur"]]
            st.dataframe(comp, hide_index=True, width="stretch")

            import plotly.graph_objects as go
            z = float(altman["z_prime"])
            fig = go.Figure(go.Bar(
                x=[z], y=["Z'-Score"], orientation="h",
                marker=dict(color=["#2E7D32" if z >= 2.9
                                   else "#F2A900" if z >= 1.23 else "#B3261E"]),
                text=[f"{z:.2f}"], textposition="outside",
            ))
            fig.add_vline(x=1.23, line=dict(color="#B3261E", dash="dash"),
                          annotation_text="1,23 — détresse")
            fig.add_vline(x=2.90, line=dict(color="#2E7D32", dash="dash"),
                          annotation_text="2,90 — sain")
            fig.update_layout(
                height=260, xaxis=dict(range=[0, max(6, z * 1.3)],
                                       title="Z'-Score"),
                yaxis=dict(visible=False),
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                title=dict(text="<b>Positionnement sur l'échelle d'Altman</b>",
                           font=dict(size=15)),
                margin=dict(l=20, r=30, t=60, b=40),
            )
            st.plotly_chart(fig, width="stretch")
            st.caption(
                "Le Z'-Score (Altman, 1983) est calibré sur des entreprises "
                "manufacturières non cotées ; le Z''-Score est préférable pour les "
                "activités de services ou les marchés émergents."
            )

    # -------------------------- positionnement sectoriel --------------------- #
    with onglets[4]:
        benchmark = cfg.SECTOR_BENCHMARKS.get(st.session_state["secteur"], {})
        st.plotly_chart(
            charts.radar_ratios_vs_benchmark(result.detail_frame(ratios), benchmark),
            width="stretch",
        )
        if not benchmark:
            st.info("Aucun repère n'est défini pour « Autre / non précisé ». "
                    "Complétez `SECTOR_BENCHMARKS` dans `src/config.py`.")
        else:
            lignes = []
            for key, ref in benchmark.items():
                spec = cfg.RATIO_BY_KEY.get(key)
                if spec is None:
                    continue
                valeur = ratios.get(key)
                if not is_number(valeur):
                    continue
                ecart_txt, _ = libelle_ecart(valeur, ref, spec.unit,
                                            spec.higher_is_better)
                lignes.append({
                    "Ratio": spec.label.split(" (")[0],
                    "Entreprise": formater_valeur(valeur, spec.unit),
                    "Secteur": formater_valeur(ref, spec.unit),
                    "Écart": ecart_txt,
                    "Sens favorable": "plus haut" if spec.higher_is_better
                    else "plus bas",
                    "Note /100": result.ratio_scores.get(key),
                })
            st.dataframe(
                pd.DataFrame(lignes), hide_index=True, width="stretch",
                column_config={
                    "Note /100": st.column_config.ProgressColumn(
                        "Note /100", min_value=0, max_value=100, format="%.0f"
                    ),
                },
            )


# --------------------------------------------------------------------------- #
# Page : prévisions et scénarios
# --------------------------------------------------------------------------- #

def page_previsions(analyse_courante: dict) -> None:
    st.title("🔮 Prévisions & scénarios")
    donnees = analyse_courante["donnees"]

    st.markdown(
        "Le moteur projette le compte de résultat, le bilan et le score de "
        "risque sur plusieurs exercices. Les hypothèses ci-dessous sont "
        "explicites : modifiez-les pour tester la robustesse de l'entreprise."
    )

    # ------------------------------- hypothèses ------------------------------ #
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        scenario = st.radio(
            "Scénario", list(cfg.DEFAULT_SCENARIOS.keys()) + ["Personnalisé"],
            index=list(cfg.DEFAULT_SCENARIOS.keys()).index(
                st.session_state["scenario"]
            ) if st.session_state["scenario"] in cfg.DEFAULT_SCENARIOS else 0,
            horizontal=True,
        )
        st.session_state["scenario"] = scenario
    with c2:
        horizon = st.slider("Horizon (exercices)", 1, 5,
                            int(st.session_state["horizon"]))
        st.session_state["horizon"] = horizon
    with c3:
        if scenario in cfg.DEFAULT_SCENARIOS:
            st.caption(cfg.DEFAULT_SCENARIOS[scenario]["description"])

    base_hyp = forecast.assumptions_from_scenario(
        scenario if scenario in cfg.DEFAULT_SCENARIOS else "Base"
    )
    if scenario == "Personnalisé":
        base_hyp = dict(st.session_state["hypotheses"])

    with st.expander("⚙️ Hypothèses de projection", expanded=(scenario == "Personnalisé")):
        h1, h2, h3, h4 = st.columns(4)
        with h1:
            croissance = st.slider("Croissance annuelle du CA (%)",
                                   -30.0, 40.0, base_hyp["croissance_ca"] * 100,
                                   0.5, disabled=(scenario != "Personnalisé")) / 100.0
            marge_evo = st.slider("Évolution de la marge d'EBE (points)",
                                  -10.0, 10.0, base_hyp["evolution_marge_ebe"] * 100,
                                  0.25, disabled=(scenario != "Personnalisé")) / 100.0
        with h2:
            var_dso = st.slider("Variation du DSO (jours)", -30.0, 60.0,
                                base_hyp["variation_dso"], 1.0,
                                disabled=(scenario != "Personnalisé"))
            var_dio = st.slider("Variation du DIO (jours)", -30.0, 60.0,
                                base_hyp["variation_dio"], 1.0,
                                disabled=(scenario != "Personnalisé"))
        with h3:
            var_dpo = st.slider("Variation du DPO (jours)", -30.0, 60.0,
                                base_hyp["variation_dpo"], 1.0,
                                disabled=(scenario != "Personnalisé"))
            capex = st.slider("Investissements (% du CA)", 0.0, 15.0,
                              base_hyp["capex_pct_ca"] * 100, 0.5,
                              disabled=(scenario != "Personnalisé")) / 100.0
        with h4:
            taux = st.slider("Taux d'intérêt de la dette (%)", 1.0, 15.0,
                             base_hyp["taux_interet_dette"] * 100, 0.25,
                             disabled=(scenario != "Personnalisé")) / 100.0
            payout = st.slider("Distribution de dividendes (% du résultat)",
                               0.0, 100.0, base_hyp["payout_dividendes"] * 100, 5.0,
                               disabled=(scenario != "Personnalisé")) / 100.0
            remb = st.slider("Remboursement annuel de la dette LT (%)",
                             0.0, 50.0, base_hyp["remboursement_dette"] * 100, 1.0,
                             disabled=(scenario != "Personnalisé")) / 100.0

    hypotheses = {
        "croissance_ca": croissance,
        "evolution_marge_ebe": marge_evo,
        "variation_dso": var_dso,
        "variation_dio": var_dio,
        "variation_dpo": var_dpo,
        "capex_pct_ca": capex,
        "taux_interet_dette": taux,
        "payout_dividendes": payout,
        "remboursement_dette": remb,
    }
    st.session_state["hypotheses"] = hypotheses

    projection = forecast.project(donnees, hypotheses, horizon=horizon)
    if projection.empty:
        st.error("Projection impossible : le chiffre d'affaires de l'exercice "
                 "analysé doit être strictement positif.")
        return

    rupture = forecast.first_breach_year(projection)
    dernier = projection.iloc[-1]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"Score à l'horizon {horizon} an(s)", f"{num(dernier['score']):.1f}/100",
              delta=f"{num(dernier['score']) - num(projection.iloc[0]['score']):+.1f} pts")
    c2.metric(f"Trésorerie {int(num(dernier['annee']))}", m(dernier["tresorerie"]))
    c3.metric("Chiffre d'affaires projeté", m(dernier["chiffre_affaires"]),
              delta=f"{num(dernier['chiffre_affaires']) / max(num(projection.iloc[0]['chiffre_affaires']), 1) - 1:+.1%}")
    c4.metric("Besoin de financement cumulé",
              m(sum(num(v) for v in projection["gap_tresorerie"])))

    if rupture:
        st.error(
            f"🚨 Rupture détectée en **{rupture['annee']}** : "
            + (f"trésorerie négative ({m(rupture['tresorerie'])}) — "
               if rupture["tresorerie"] < 0 else "")
            + (f"score dégradé à {rupture['score']:.0f}/100 — "
               if rupture["score"] < 50 else "")
            + (f"capitaux propres négatifs ({m(rupture['capitaux_propres'])}) — "
               if rupture["capitaux_propres"] < 0 else "")
            + f"besoin de financement estimé {m(rupture['gap'])}. "
            "Anticipez en activant les actions préventives de la page dédiée."
        )
    else:
        st.success("✅ Aucune rupture de trésorerie ni franchissement du seuil de "
                   f"score sur les {horizon} exercice(s) projetés, dans ce scénario.")

    onglets = st.tabs(["📈 Trajectoire", "💧 Trésorerie et BFR",
                       "🔥 Carte des ratios", "🔀 Comparaison des scénarios",
                       "📋 Tableau détaillé"])

    with onglets[0]:
        st.plotly_chart(charts.line_trajectoire_score(projection),
                        width="stretch")
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(
                charts.line_projection(
                    projection, ["chiffre_affaires", "ebe"],
                    {"chiffre_affaires": "Chiffre d'affaires", "ebe": "EBE"},
                    title="Activité et rentabilité projetées",
                ),
                width="stretch",
            )
        with c2:
            st.plotly_chart(
                charts.line_projection(
                    projection, ["capitaux_propres", "dettes_financieres"],
                    {"capitaux_propres": "Capitaux propres",
                     "dettes_financieres": "Dettes financières"},
                    title="Structure financière projetée",
                ),
                width="stretch",
            )

    with onglets[1]:
        st.plotly_chart(charts.bar_tresorerie_projection(projection),
                        width="stretch")
        annee_wf = st.selectbox(
            "Exercice détaillé (formation de la trésorerie)",
            [int(num(a)) for a in projection["annee"]],
            index=min(1, len(projection) - 1),
        )
        ligne = projection[projection["annee"] == annee_wf].iloc[0]
        st.plotly_chart(charts.waterfall_tresorerie(ligne),
                        width="stretch")
        st.caption(
            "La cascade montre l'origine du mouvement de trésorerie : "
            "capacité d'autofinancement, variation du BFR, investissements, "
            "remboursement de la dette et dividendes."
        )

    with onglets[2]:
        st.plotly_chart(charts.heatmap_ratio_scores(projection),
                        width="stretch")
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(
                charts.line_projection(
                    projection, ["dso", "dio", "dpo"],
                    {"dso": "DSO", "dio": "DIO", "dpo": "DPO"},
                    title="Délais de rotation projetés", y_title="jours",
                    y_format=".0f",
                ),
                width="stretch",
            )
        with c2:
            st.plotly_chart(
                charts.line_projection(
                    projection, ["marge_ebe", "marge_nette"],
                    {"marge_ebe": "Marge d'EBE", "marge_nette": "Marge nette"},
                    title="Marges projetées", y_title="% du CA",
                    y_format=".1%",
                ),
                width="stretch",
            )

    with onglets[3]:
        scenarios = forecast.compare_scenarios(donnees, horizon=horizon,
                                               custom=hypotheses)
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(
                charts.line_scenarios(scenarios, "score", "Score /100", hline=50),
                width="stretch",
            )
        with c2:
            st.plotly_chart(
                charts.line_scenarios(scenarios, "tresorerie", "Trésorerie",
                                      hline=0),
                width="stretch",
            )
        annee_ref = int(num(dernier["annee"]))
        st.plotly_chart(
            charts.bar_scenario_kpis(scenarios, annee_ref),
            width="stretch",
        )
        st.plotly_chart(charts.radar_scenarios(scenarios),
                        width="stretch")

        lignes_synthese = []
        for nom, df in scenarios.items():
            if df is None or df.empty:
                continue
            dernier_s = df.iloc[-1]
            rup = forecast.first_breach_year(df)
            lignes_synthese.append({
                "Scénario": nom,
                "Score final": round(num(dernier_s["score"]), 1),
                "Classe finale": dernier_s["classe"],
                "PD finale": f"{num(dernier_s['pd_expert']):.1%}",
                "Trésorerie finale": m(dernier_s["tresorerie"]),
                "CA final": m(dernier_s["chiffre_affaires"]),
                "Rupture détectée": f"{rup['annee']}" if rup else "aucune",
            })
        st.dataframe(pd.DataFrame(lignes_synthese), hide_index=True,
                     width="stretch")

    with onglets[4]:
        colonnes = ["annee", "chiffre_affaires", "ebe", "resultat_net", "caf",
                    "capex", "remboursement_dette", "dividendes",
                    "variation_bfr", "tresorerie", "bfr", "capitaux_propres",
                    "dettes_financieres", "total_actif", "liquidite_generale",
                    "autonomie_financiere", "capacite_remboursement",
                    "marge_ebe", "marge_nette", "dso", "dio", "dpo", "score",
                    "classe", "pd_expert", "gap_tresorerie"]
        tableau = projection[[c for c in colonnes if c in projection.columns]].copy()
        tableau = tableau.rename(columns={
            "annee": "Exercice", "chiffre_affaires": "CA", "ebe": "EBE",
            "resultat_net": "Résultat net", "caf": "CAF", "capex": "Investissements",
            "remboursement_dette": "Remboursement dette",
            "dividendes": "Dividendes", "variation_bfr": "Variation BFR",
            "tresorerie": "Trésorerie", "bfr": "BFR",
            "capitaux_propres": "Capitaux propres",
            "dettes_financieres": "Dettes financières",
            "total_actif": "Total actif",
            "liquidite_generale": "Liquidité générale",
            "autonomie_financiere": "Autonomie financière",
            "capacite_remboursement": "Dette / EBE",
            "marge_ebe": "Marge EBE", "marge_nette": "Marge nette",
            "dso": "DSO", "dio": "DIO", "dpo": "DPO", "score": "Score",
            "classe": "Classe", "pd_expert": "PD expert",
            "gap_tresorerie": "Besoin de financement",
        })
        st.dataframe(tableau, hide_index=True, width="stretch",
                     height=420)
        c1, c2 = st.columns(2)
        with c1:
            st.download_button(
                "⬇️ Exporter la projection (CSV)",
                data=io_utils.csv_bytes(tableau),
                file_name="projection_riskpilot.csv", mime="text/csv",
                width="stretch",
            )
        with c2:
            st.download_button(
                "⬇️ Exporter la projection (Excel)",
                data=io_utils.excel_bytes({
                    "Projection": tableau,
                    "Hypothèses": pd.DataFrame(
                        [{"Hypothèse": k, "Valeur": v}
                         for k, v in hypotheses.items()]
                    ),
                }),
                file_name="projection_riskpilot.xlsx",
                mime="application/vnd.openxmlformats-officedocument."
                     "spreadsheetml.sheet",
                width="stretch",
            )


# --------------------------------------------------------------------------- #
# Page : plan d'actions préventives
# --------------------------------------------------------------------------- #

def page_actions(analyse_courante: dict) -> None:
    st.title("🛠️ Plan d'actions préventives")
    st.markdown(
        "Les actions ci-dessous découlent directement des faiblesses détectées. "
        "Chacune est reliée à un ratio cible : le **gain de score** indiqué "
        "correspond à la correction de ce seul indicateur."
    )

    result = analyse_courante["result"]
    ratios = analyse_courante["ratios"]
    agg = analyse_courante["aggregates"]

    plan = actions_mod.build_action_plan(
        data=analyse_courante["donnees"],
        ratios=ratios,
        metrics=agg,
        result=result,
        benchmark=cfg.SECTOR_BENCHMARKS.get(st.session_state["secteur"], {}),
        symbole_devise=symbole(),
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Score actuel", f"{result.score:.1f}/100")
    c2.metric("Score atteignable", f"{plan.attrs.get('score_cible', result.score):.1f}/100",
              delta=f"{plan.attrs.get('score_cible', result.score) - result.score:+.1f} pts")
    c3.metric("PD actuelles", f"{result.pd_expert:.1%}",
              delta=f"→ {plan.attrs.get('pd_cible', result.pd_expert):.1%}",
              delta_color="inverse")
    c4.metric("Actions identifiées", f"{plan.attrs.get('nb_actions', 0)}")

    if plan.empty:
        st.success(
            "✅ Aucune faiblesse ne déclenche d'action prioritaire avec les seuils "
            "actuels. Poursuivez le suivi régulier des indicateurs et anticipez "
            "les points de retournement par la page « Prévisions & scénarios »."
        )
        return

    st.info(
        "Le score atteignable suppose la **mise en œuvre simultanée** de "
        "l'ensemble des actions, chacun des ratios concernés rejoignant sa cible. "
        "Il s'agit d'un potentiel théorique, à confronter aux moyens disponibles."
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        priorites = ["Toutes"] + sorted(plan["Priorité"].unique().tolist())
        filtre_priorite = st.multiselect("Filtrer par priorité", priorites,
                                         default=["Toutes"])
    with c2:
        themes = ["Tous"] + sorted(plan["Thème"].unique().tolist())
        filtre_theme = st.multiselect("Filtrer par thème", themes, default=["Tous"])
    with c3:
        efforts = ["Tous"] + sorted(plan["Effort"].unique().tolist())
        filtre_effort = st.multiselect("Filtrer par effort", efforts, default=["Tous"])

    vue = plan.copy()
    if "Toutes" not in filtre_priorite and filtre_priorite:
        vue = vue[vue["Priorité"].isin(filtre_priorite)]
    if "Tous" not in filtre_theme and filtre_theme:
        vue = vue[vue["Thème"].isin(filtre_theme)]
    if "Tous" not in filtre_effort and filtre_effort:
        vue = vue[vue["Effort"].isin(filtre_effort)]

    colonnes_vue = ["N°", "Priorité", "Horizon", "Thème", "Action préventive",
                    "Gain score (pts)", "Impact trésorerie estimé",
                    "Impact résultat estimé", "Effort", "Responsable suggéré"]
    st.dataframe(
        vue[colonnes_vue], hide_index=True, width="stretch", height=380,
        column_config={
            "Gain score (pts)": st.column_config.NumberColumn(
                "Gain score (pts)", format="%.1f"
            ),
        },
    )

    st.markdown("##### Détail des actions")
    for _, action in vue.iterrows():
        couleur = {"🔴 Immédiate": "#B3261E", "🟠 Courte échéance": "#E8710A",
                   "🟡 Moyenne échéance": "#F2A900",
                   "🟢 Action structurelle": "#2E7D32"}.get(action["Priorité"], "#1F4E79")
        with st.expander(f"{action['N°']}. {action['Action préventive']} "
                         f"· {action['Priorité']} · {action['Thème']}"):
            st.markdown(
                f"<span class='rp-badge' style='background:{couleur}'>"
                f"{action['Horizon']}</span>&nbsp;&nbsp;"
                f"<span class='rp-small'>Effort : {action['Effort']} · "
                f"Responsable : {action['Responsable suggéré']}</span>",
                unsafe_allow_html=True,
            )
            st.markdown(action["Description"])
            d1, d2, d3, d4 = st.columns(4)
            d1.markdown(f"**Déclencheur**\n\n{action['Déclencheur']}")
            d2.markdown(f"**Objectif cible**\n\n{action['Objectif cible'] or '—'}")
            d3.markdown(f"**Indicateur de suivi**\n\n{action['Indicateur de suivi'] or '—'}")
            gain = action["Gain score (pts)"]
            gain_texte = f"{gain:+.1f} pts" if pd.notna(gain) else "non chiffré"
            d4.markdown(
                f"**Impacts estimés**\n\n"
                f"Score : {gain_texte}\n\n"
                f"Trésorerie : {action['Impact trésorerie estimé']}\n\n"
                f"Résultat : {action['Impact résultat estimé']}"
            )

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            "⬇️ Exporter le plan d'actions (CSV)",
            data=io_utils.csv_bytes(plan), file_name="plan_actions_riskpilot.csv",
            mime="text/csv", width="stretch",
        )
    with c2:
        synthese = pd.DataFrame({
            "Entreprise": [st.session_state["entreprise"]],
            "Exercice": [int(num(analyse_courante["donnees"].get("annee")))],
            "Score actuel": [round(result.score, 1)],
            "Score atteignable": [plan.attrs.get("score_cible")],
            "PD actuelle": [round(result.pd_expert, 4)],
            "PD cible": [plan.attrs.get("pd_cible")],
            "Nombre d'actions": [plan.attrs.get("nb_actions")],
            "Actions immédiates": [
                int((plan["Priorité"] == "🔴 Immédiate").sum())
            ],
        })
        st.download_button(
            "⬇️ Exporter la synthèse du plan (Excel)",
            data=io_utils.excel_bytes({"Plan d'actions": plan,
                                       "Synthèse": synthese}),
            file_name="plan_actions_riskpilot.xlsx",
            mime="application/vnd.openxmlformats-officedocument."
                 "spreadsheetml.sheet",
            width="stretch",
        )

    st.caption(
        "Les actions proposées ont une portée générale : leur mise en œuvre doit "
        "être validée avec votre expert-comptable, votre conseil juridique et "
        "votre banque. En cas de difficulté avérée, les dispositifs de prévention "
        "amiable (mandat ad hoc, conciliation) peuvent être mobilisés avant toute "
        "cessation des paiements."
    )


# --------------------------------------------------------------------------- #
# Page : portefeuille
# --------------------------------------------------------------------------- #

def _synthese_portefeuille(df: pd.DataFrame) -> pd.DataFrame:
    lignes = []
    if "entreprise" not in df.columns:
        df = df.copy()
        df["entreprise"] = "Entreprise"
    for nom, groupe in df.groupby("entreprise"):
        groupe = groupe.sort_values("annee") if "annee" in groupe.columns else groupe
        lignes_brutes = [row.to_dict() for _, row in groupe.iterrows()]
        # croissance calculée sur l'année précédente de la même entreprise
        for i, ligne in enumerate(lignes_brutes):
            prev = lignes_brutes[i - 1]["chiffre_affaires"] if i > 0 else None
            a = analyse(ligne, prev_ca=prev, modele=None)
            if i == len(lignes_brutes) - 1:
                lignes.append({
                    "entreprise": nom,
                    "secteur": ligne.get("secteur", st.session_state["secteur"]),
                    "annee": int(num(ligne.get("annee"))),
                    "chiffre_affaires": a["aggregates"]["chiffre_affaires"],
                    "total_actif": a["aggregates"]["total_actif"],
                    "capitaux_propres": a["aggregates"]["capitaux_propres"],
                    "tresorerie": a["aggregates"]["tresorerie"],
                    "score": a["result"].score,
                    "classe": a["result"].grade,
                    "pd_expert": a["result"].pd_expert,
                    "z_prime": a["altman"].get("z_prime"),
                    "alertes": len(a["alertes"]),
                    "nb_alertes_critiques": int(
                        (a["alertes"]["Niveau"] == "critique").sum()
                    ) if not a["alertes"].empty else 0,
                })
    out = pd.DataFrame(lignes)
    if out.empty:
        return out
    out["pd_combinee"] = out["pd_expert"]
    return out.sort_values("score").reset_index(drop=True)


def page_portefeuille() -> None:
    st.title("🏢 Portefeuille multi-entreprises")
    st.markdown(
        "Analysez simultanément plusieurs sociétés (banque, fonds, groupe, "
        "cabinet) et identifiez celles qui nécessitent un accompagnement "
        "prioritaire."
    )

    if st.session_state["portefeuille"].empty:
        st.info(
            "Aucun portefeuille chargé. Importez un fichier multi-entreprises "
            "(une ligne par entreprise et par exercice, avec une colonne "
            "« Entreprise »), ou explorez le portefeuille de démonstration."
        )
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("🎯 Charger le portefeuille de démonstration",
                         type="primary", width="stretch"):
                st.session_state["portefeuille"] = io_utils.exemple_portefeuille()
                st.rerun()
        with c2:
            st.download_button(
                "⬇️ Modèle de fichier multi-entreprises",
                data=io_utils.csv_bytes(io_utils.modele_fichier_complet()),
                file_name="modele_portefeuille_riskpilot.csv", mime="text/csv",
                width="stretch",
            )
        with c3:
            fichier = st.file_uploader("Fichier portefeuille",
                                       type=["csv", "xlsx", "xls"],
                                       label_visibility="collapsed")
            if fichier is not None:
                try:
                    st.session_state["portefeuille"] = io_utils.lire_fichier(
                        fichier.name, fichier.getvalue()
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Lecture impossible : {exc}")
        return

    synthese = _synthese_portefeuille(st.session_state["portefeuille"])
    if synthese.empty:
        st.warning("Aucune entreprise exploitable dans le fichier chargé.")
        if st.button("🗑️ Vider le portefeuille"):
            st.session_state["portefeuille"] = pd.DataFrame()
            st.rerun()
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Entreprises analysées", len(synthese))
    c2.metric("Score moyen", f"{synthese['score'].mean():.1f}/100")
    c3.metric("En classe D ou E",
              int(synthese["classe"].isin(["D", "E"]).sum()))
    c4.metric("Alertes critiques",
              int(synthese["nb_alertes_critiques"].sum()))

    c1, c2 = st.columns([1, 1])
    with c1:
        st.plotly_chart(charts.scatter_portefeuille(synthese),
                        width="stretch")
    with c2:
        st.plotly_chart(charts.bar_portefeuille_scores(synthese),
                        width="stretch")

    st.markdown("##### Tableau de bord du portefeuille")
    vue = synthese.copy()
    vue["chiffre_affaires"] = vue["chiffre_affaires"].map(m)
    vue["total_actif"] = vue["total_actif"].map(m)
    vue["capitaux_propres"] = vue["capitaux_propres"].map(m)
    vue["tresorerie"] = vue["tresorerie"].map(m)
    vue["pd_expert"] = vue["pd_expert"].map(lambda v: f"{num(v):.2%}")
    vue["z_prime"] = vue["z_prime"].map(
        lambda v: f"{num(v):.2f}" if is_number(v) else "n.d."
    )
    vue = vue.rename(columns={
        "entreprise": "Entreprise", "secteur": "Secteur", "annee": "Exercice",
        "chiffre_affaires": "Chiffre d'affaires", "total_actif": "Total actif",
        "capitaux_propres": "Capitaux propres", "tresorerie": "Trésorerie",
        "score": "Score", "classe": "Classe", "pd_expert": "PD expert",
        "z_prime": "Z' Altman", "alertes": "Alertes",
        "nb_alertes_critiques": "dont critiques",
    }).drop(columns=["pd_combinee"])
    st.dataframe(vue, hide_index=True, width="stretch", height=320)

    st.divider()
    st.markdown("##### Analyse détaillée et suivi")
    choix = st.selectbox("Sélectionner une entreprise", synthese["entreprise"].tolist())
    ligne = synthese[synthese["entreprise"] == choix].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Score", f"{ligne['score']:.1f}/100")
    c2.metric("Classe", f"{ligne['classe']}")
    c3.metric("PD expert", f"{ligne['pd_expert']:.1%}")
    c4.metric("Alertes critiques", int(ligne["nb_alertes_critiques"]))

    portefeuille = st.session_state["portefeuille"]
    hist= portefeuille[portefeuille["entreprise"].astype(str) == str(choix)]
    if not hist.empty and "annee" in hist.columns:
        agregats = []
        hist = hist.sort_values("annee")
        lignes_brutes= [row.to_dict() for _, row in hist.iterrows()]
        for i, d in enumerate(lignes_brutes):
            a = compute_aggregates(d)
            agregats.append({
                "annee": int(num(d.get("annee"))),
                "chiffre_affaires": a["chiffre_affaires"],
                "ebe": a["ebe"],
                "resultat_net": a["resultat_net"],
                "tresorerie": a["tresorerie"],
                "capitaux_propres": a["capitaux_propres"],
            })
        df_hist = pd.DataFrame(agregats)
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(
                charts.indicator_evolution(df_hist, "chiffre_affaires",
                                           "Chiffre d'affaires"),
                width="stretch",
            )
        with c2:
            st.plotly_chart(
                charts.indicator_evolution(df_hist, "tresorerie", "Trésorerie"),
                width="stretch",
            )

    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("🔍 Charger dans l'analyse détaillée", type="primary",
                     width="stretch"):
            derniere = hist.sort_values("annee").iloc[-1].to_dict()
            autres = hist.sort_values("annee").iloc[:-1]
            st.session_state["historique"] = autres.reset_index(drop=True)
            charger_donnees(derniere, nom=str(choix),
                            secteur=str(derniere.get("secteur",
                                                      st.session_state["secteur"])))
    with c2:
        st.download_button(
            "⬇️ Exporter le portefeuille (CSV)",
            data=io_utils.csv_bytes(vue),
            file_name="portefeuille_riskpilot.csv", mime="text/csv",
            width="stretch",
        )
    with c3:
        if st.button("🗑️ Vider le portefeuille", width="stretch"):
            st.session_state["portefeuille"] = pd.DataFrame()
            st.rerun()


# --------------------------------------------------------------------------- #
# Page : modèle d'apprentissage
# --------------------------------------------------------------------------- #

def page_ml(analyse_courante: dict) -> None:
    st.title("🧠 Modèle d'apprentissage automatique")
    st.markdown(
        "Le modèle estime la **probabilité de défaut à 12 mois** à partir de "
        "19 variables financières. Il vient compléter — et non remplacer — le "
        "score expert et le Z'-Score d'Altman."
    )

    modele = charger_modele(st.session_state.get("donnees_ml", ""))
    if not modele.available:
        st.error(f"Modèle indisponible : {modele.reason}")
        st.markdown(
            "Installez la bibliothèque `scikit-learn` "
            "(`pip install scikit-learn`) puis relancez l'application. "
            "L'application reste pleinement utilisable en mode expert + Altman."
        )
        return

    if not st.session_state.get("ml_actif", True):
        st.warning("Le modèle est désactivé dans la barre latérale : il n'est pas "
                   "pris en compte dans la probabilité combinée.")
        if st.button("Activer le modèle"):
            st.session_state["ml_actif"] = True
            st.rerun()

    type_source = ("Données réelles" if "import" in modele.source
                   else "Démonstration")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Entraînement", type_source)
    c2.metric("Observations", f"{modele.n_samples:,}".replace(",", " "))
    c3.metric("Taux de défaut", f"{modele.default_rate:.1%}")
    c4.metric("AUC (régression logistique)",
              f"{modele.metrics.get('auc_logistique', float('nan')):.3f}")

    st.caption(
        f"Source : {modele.source}. Une AUC de 1 correspond à un modèle parfait, "
        "0,5 à un modèle sans pouvoir discriminant. Le modèle de démonstration "
        "sert à illustrer la démarche ; réentraînez-le sur vos données réelles "
        "pour l'utiliser en production."
    )

    onglets = st.tabs(["🏢 Prédiction pour l'entreprise analysée",
                       "📊 Performance et variables",
                       "🎓 Entraîner sur mes données"])

    with onglets[0]:
        pd_ml = analyse_courante["pd_ml"]
        if pd_ml is None:
            st.info("La prédiction n'est pas disponible pour cette entreprise "
                    "(ratios insuffisants).")
        else:
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("PD prédite par le modèle", f"{pd_ml:.1%}")
            c2.metric("PD expert", f"{analyse_courante['result'].pd_expert:.1%}")
            pd_alt = analyse_courante["altman"].get("pd")
            c3.metric("PD Altman", f"{pd_alt:.1%}" if is_number(pd_alt) else "n.d.")
            c4.metric("PD combinée retenue",
                      f"{(analyse_courante['pd_combinee'] or pd_ml):.1%}")
            st.caption(
                "Pondération appliquée : "
                + " · ".join(f"{k} {v:.0%}"
                             for k, v in (analyse_courante["poids_pd"] or {}).items())
                + ". Les moteurs indisponibles sont redistribués automatiquement."
            )
            if not analyse_courante["contributions"].empty:
                st.plotly_chart(
                    charts.bar_contributions(analyse_courante["contributions"]),
                    width="stretch",
                )
                st.markdown(
                    "Les barres rouges correspondent aux variables qui **aggravent** "
                    "le risque, les vertes à celles qui le **réduisent**. "
                    "L'écart standardisé mesure l'éloignement de la valeur observée "
                    "par rapport à la moyenne de la population d'entraînement."
                )
                with st.expander("Détail chiffré des contributions"):
                    st.dataframe(analyse_courante["contributions"],
                                 hide_index=True, width="stretch")

    with onglets[1]:
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(charts.bar_feature_importance(modele.feature_importance),
                            width="stretch")
        with c2:
            st.markdown("##### Qualité du modèle")
            qualite = pd.DataFrame([
                {"Indicateur": "AUC — régression logistique",
                 "Valeur": modele.metrics.get("auc_logistique")},
                {"Indicateur": "AUC — forêt aléatoire",
                 "Valeur": modele.metrics.get("auc_foret_aleatoire")},
                {"Indicateur": "Observations d'apprentissage",
                 "Valeur": modele.metrics.get("n_apprentissage")},
                {"Indicateur": "Observations de test",
                 "Valeur": modele.metrics.get("n_test")},
                {"Indicateur": "Taux de défaut de la population",
                 "Valeur": modele.default_rate},
            ])
            st.dataframe(qualite, hide_index=True, width="stretch")
            st.markdown(
                "La régression logistique est retenue comme moteur principal pour "
                "sa **transparence** : chaque prédiction peut être décomposée "
                "variable par variable. La forêt aléatoire sert de contrôle de "
                "performance."
            )
        st.markdown("##### Coefficients du modèle (effet sur le risque de défaut)")
        st.dataframe(modele.coefficients, hide_index=True, width="stretch",
                     height=380)
        st.caption(
            "Un coefficient positif signifie que la hausse de la variable "
            "**augmente** la probabilité de défaut (à variables constantes). "
            "Les variables sont standardisées, donc les coefficients sont "
            "comparables entre eux."
        )

    with onglets[2]:
        st.markdown(
            "Fournissez un historique réel de défaillances : **une ligne par "
            "entreprise et par exercice**, les colonnes ci-dessous, plus une "
            "colonne `defaut` (1 = l'entreprise a fait défaut dans les 12 mois, "
            "0 = non). Au moins 120 lignes et les deux classes sont nécessaires."
        )
        st.code(", ".join(ml_model.FEATURES + ["defaut"]), language="text")
        c1, c2 = st.columns(2)
        with c1:
            st.download_button(
                "⬇️ Modèle de jeu d'entraînement (CSV)",
                data=io_utils.csv_bytes(ml_model.template_training_dataset(300)),
                file_name="modele_entrainement_riskpilot.csv",
                mime="text/csv", width="stretch",
            )
        with c2:
            if st.session_state.get("donnees_ml"):
                if st.button("↩️ Revenir au modèle de démonstration",
                             width="stretch"):
                    st.session_state["donnees_ml"] = ""
                    st.rerun()

        fichier = st.file_uploader("Historique de défaillances",
                                   type=["csv", "xlsx", "xls"],
                                   key="upload_ml")
        if fichier is not None:
            try:
                df = pd.read_csv(io.BytesIO(fichier.getvalue()), sep=None,
                                 engine="python")
            except Exception:
                try:
                    df = pd.read_excel(io.BytesIO(fichier.getvalue()))
                except Exception as exc:
                    st.error(f"Lecture impossible : {exc}")
                    df = pd.DataFrame()
            if not df.empty:
                st.dataframe(df.head(10), width="stretch", height=220)
                st.caption(f"{len(df)} ligne(s) détectée(s).")
                if st.button("🚀 Réentraîner le modèle sur ce fichier",
                             type="primary"):
                    st.session_state["donnees_ml"] = df.to_json(orient="columns")
                    st.rerun()

        if st.session_state.get("donnees_ml"):
            st.success("Le modèle est actuellement entraîné sur vos données.")
        else:
            st.info("Le modèle est actuellement entraîné sur le jeu de "
                    "démonstration synthétique.")

        st.divider()
        st.markdown("##### Hypothèses et limites")
        st.markdown(
            """
* La qualité du modèle dépend entièrement de la **représentativité** de
  l'échantillon : un historique composé d'un seul secteur ou d'une seule
  taille d'entreprise produira des prédictions peu fiables ailleurs.
* Les entreprises ayant fait défaut sont souvent **sous-représentées** dans les
  bases disponibles : vérifiez la composition de votre échantillon.
* Un modèle statistique ne connaît **pas le contexte** : changement de dirigeant,
  litige majeur, perte de marché. Le score expert et les signaux faibles
  qualitatifs couvrent cette dimension.
* La probabilité de défaut est une **estimation**, jamais une certitude :
  elle doit alimenter un jugement, pas le remplacer.
            """
        )


# --------------------------------------------------------------------------- #
# Application
# --------------------------------------------------------------------------- #

def main() -> None:
    _init_state()
    page = sidebar()

    donnees = st.session_state["donnees"]
    historique = st.session_state["historique"]
    prev_ca = prev_ca_effectif(donnees, historique)

    if page == PAGES[0]:
        page_accueil()
        return

    if page == PAGES[1]:
        page_saisie()
        return

    besoin_ml = page in (PAGES[3], PAGES[7])
    modele = modele_courant() if besoin_ml else None
    analyse_courante = analyse(donnees, prev_ca=prev_ca, modele=modele)

    if page == PAGES[2]:
        page_diagnostic(analyse_courante)
    elif page == PAGES[3]:
        page_score(analyse_courante)
    elif page == PAGES[4]:
        page_previsions(analyse_courante)
    elif page == PAGES[5]:
        page_actions(analyse_courante)
    elif page == PAGES[6]:
        page_portefeuille()
    elif page == PAGES[7]:
        page_ml(analyse_courante)


main()
