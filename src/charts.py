"""
RiskPilot - illustrations graphiques (Plotly).

Toutes les fonctions retournent un objet ``plotly.graph_objects.Figure``
directement affichable dans Streamlit. Aucune ne dépend de Streamlit, ce qui
permet de les réutiliser dans un notebook ou un test.
"""

from __future__ import annotations

import math
from typing import Any, Optional

import pandas as pd
import plotly.graph_objects as go

from . import config as cfg
from .ratios import is_number, num


# --------------------------------------------------------------------------- #
# Palette et helpers
# --------------------------------------------------------------------------- #

COLOR_PRIMARY = "#22D3C5"      # Turquoise principal
COLOR_SECONDARY = "#38BDF8"    # Bleu lumineux
COLOR_GOOD = "#22C55E"         # Vert : situation favorable
COLOR_WARN = "#FBBF24"         # Jaune : vigilance
COLOR_BAD = "#F87171"          # Rouge : risque élevé
COLOR_NEUTRAL = "#9DB0C5"      # Gris bleuté
COLOR_GRID = "rgba(157,176,197,0.18)"

SEQUENCE = [
    "#22D3C5", "#38BDF8", "#0EA5E9", "#818CF8",
    "#2DD4BF", "#A78BFA", "#FBBF24", "#F87171",
    "#22C55E", "#9DB0C5"
]

FONT = dict(
    family="Segoe UI, Helvetica Neue, Arial, sans-serif",
    size=13,
    color="#EAF2FA"
)


LAYOUT_BASE = dict(
    font=dict(
        family="Segoe UI, Arial, sans-serif",
        size=13,
        color="#EAF2FA"
    ),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    margin=dict(l=45, r=35, t=65, b=45),
    hoverlabel=dict(
        font_size=13,
        bgcolor="#102640",
        bordercolor="#22D3C5",
        font=dict(color="#EAF2FA")
    ),
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="left",
        x=0,
        font=dict(size=12, color="#EAF2FA")
    ),
)




def layout(**overrides) -> dict:
    """Options de mise en page : base commune + surcharges sans doublon."""
    options = dict(LAYOUT_BASE)
    options.update(overrides)
    return options


def _gauge_color(score: float) -> str:
    for c in cfg.RISK_CLASSES:
        if c["min"] <= score < c["max"]:
            return c["color"]
    return COLOR_NEUTRAL


def _score_color(score: Optional[float]) -> str:
    if score is None:
        return COLOR_NEUTRAL
    if score >= 75:
        return COLOR_GOOD
    if score >= 50:
        return COLOR_WARN
    if score >= 35:
        return "#E8710A"
    return COLOR_BAD


def empty_figure(message: str = "Données insuffisantes pour tracer ce graphique.") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False,
                       font=dict(size=14, color=COLOR_NEUTRAL))
    fig.update_layout(**LAYOUT_BASE, height=320,
                      xaxis=dict(visible=False), yaxis=dict(visible=False))
    return fig


# --------------------------------------------------------------------------- #
# 1. Jauges de synthèse
# --------------------------------------------------------------------------- #

def gauge_score(score: float, cls: dict, height: int = 300) -> go.Figure:
    """Jauge du score global de solidité financière (0-100)."""

    steps = [
        dict(
            range=[c["min"], min(c["max"], 100)],
            color=c["color"] + "33"
        )
        for c in reversed(cfg.RISK_CLASSES)
    ]

    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=score,

        number=dict(
            suffix=" / 100",
            font=dict(size=38, color="#EAF2FA"),
        ),

        delta=dict(
            reference=50,
            increasing=dict(color=COLOR_GOOD),
            decreasing=dict(color=COLOR_BAD),
            suffix=" vs seuil 50",
            font=dict(size=13),
        ),

        title=dict(
            text=(
                "<b>Solidité financière</b><br>"
                f"<span style='font-size:13px'>"
                f"Classe {cls.get('code')} — {cls.get('label')}"
                "</span>"
            ),
            font=dict(size=16, color="#EAF2FA"),
        ),

        gauge=dict(
            shape="angular",
            axis=dict(
                range=[0, 100],
                tickwidth=1,
                tickcolor=COLOR_GRID,
                tickfont=dict(size=11, color=COLOR_NEUTRAL),
            ),
            bar=dict(
                color=_gauge_color(score),
                thickness=0.30,
            ),
            bgcolor="rgba(0,0,0,0)",
            borderwidth=0,
            steps=steps,
            threshold=dict(
                line=dict(color=COLOR_PRIMARY, width=3),
                thickness=0.80,
                value=max(0, min(100, score)),
            ),
        ),
    ))

    options = dict(LAYOUT_BASE)
    options.update(
        height=height,
        margin=dict(l=30, r=30, t=85, b=35),
    )
    fig.update_layout(**options)

    return fig


def gauge_pd(
    pd_value: float,
    weights: Optional[dict] = None,
    height: int = 300
) -> go.Figure:
    """Jauge de probabilité de défaut à 12 mois (en %)."""

    pct = max(0.0, min(100.0, pd_value * 100.0))

    if pct < 5:
        color = COLOR_GOOD
    elif pct < 10:
        color = "#7CB342"
    elif pct < 20:
        color = COLOR_WARN
    elif pct < 35:
        color = "#E8710A"
    else:
        color = COLOR_BAD

    # Adaptation de l'échelle si la probabilité dépasse 60 %
    borne = max(60, min(100, int((pct + 9) // 10) * 10))

    sous_titre = ""
    if weights:
        noms = {
            "expert": "Expert",
            "altman": "Altman",
            "ml": "Apprentissage"
        }
        details = " · ".join(
            f"{noms.get(k, k)} {v:.0%}"
            for k, v in weights.items()
        )
        sous_titre = (
            f"<br><span style='font-size:11px'>"
            f"Pondération : {details}</span>"
        )

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=round(pct, 1),

        number=dict(
            suffix=" %",
            font=dict(size=38, color="#EAF2FA"),
        ),

        title=dict(
            text=(
                "<b>Probabilité de défaut</b>"
                "<br><span style='font-size:12px'>"
                "Estimation à 12 mois</span>"
                + sous_titre
            ),
            font=dict(size=15, color="#EAF2FA"),
        ),

        gauge=dict(
            shape="angular",
            axis=dict(
                range=[0, borne],
                ticksuffix=" %",
                tickwidth=1,
                tickcolor=COLOR_GRID,
                tickfont=dict(size=11, color=COLOR_NEUTRAL),
            ),
            bar=dict(
                color=color,
                thickness=0.30,
            ),
            bgcolor="rgba(0,0,0,0)",
            borderwidth=0,
            steps=[
                dict(range=[0, 5], color=COLOR_GOOD + "22"),
                dict(range=[5, 10], color="#7CB34222"),
                dict(range=[10, 20], color=COLOR_WARN + "22"),
                dict(range=[20, 35], color="#E8710A22"),
                dict(range=[35, borne], color=COLOR_BAD + "22"),
            ],
        ),
    ))

    options = dict(LAYOUT_BASE)
    options.update(
        height=height,
        margin=dict(l=30, r=30, t=85, b=35),
    )
    fig.update_layout(**options)

    return fig


def gauge_altman(
    z: Optional[float],
    height: int = 300
) -> go.Figure:
    """Positionnement sur l'échelle du Z'-Score d'Altman."""

    if not is_number(z):
        return empty_figure(
            "Z'-Score non calculable (données de bilan incomplètes)."
        )

    z = float(z)

    # Échelle adaptée aux valeurs supérieures à 6
    borne = max(6.0, float(int(z) + 1) if z > 6 else 6.0)
    pos = max(0.0, min(borne, z))

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=round(z, 2),

        number=dict(
            font=dict(size=38, color="#EAF2FA"),
            valueformat=".2f",
        ),

        title=dict(
            text=(
                "<b>Altman Z'-Score</b><br>"
                "<span style='font-size:12px'>"
                "Sain &gt; 2,90 · Gris 1,23 – 2,90 · "
                "Détresse &lt; 1,23"
                "</span>"
            ),
            font=dict(size=15, color="#EAF2FA"),
        ),

        gauge=dict(
            shape="angular",
            axis=dict(
                range=[0, borne],
                tickwidth=1,
                tickcolor=COLOR_GRID,
                tickfont=dict(size=11, color=COLOR_NEUTRAL),
            ),
            bar=dict(
                color=COLOR_PRIMARY,
                thickness=0.30,
            ),
            bgcolor="rgba(0,0,0,0)",
            borderwidth=0,
            steps=[
                dict(range=[0, 1.23], color=COLOR_BAD + "33"),
                dict(range=[1.23, 2.90], color=COLOR_WARN + "33"),
                dict(range=[2.90, borne], color=COLOR_GOOD + "33"),
            ],
            threshold=dict(
                line=dict(color=COLOR_SECONDARY, width=3),
                thickness=0.85,
                value=pos,
            ),
        ),
    ))

    options = dict(LAYOUT_BASE)
    options.update(
        height=height,
        margin=dict(l=30, r=30, t=85, b=35),
    )
    fig.update_layout(**options)

    return fig

# --------------------------------------------------------------------------- #
# 2. Analyse multidimensionnelle
# --------------------------------------------------------------------------- #

def radar_dimensions(dimensions: dict[str, Optional[float]], height: int = 380) -> go.Figure:
    """Toile d'araignée des cinq dimensions du score."""
    labels = [f"{cfg.DIMENSIONS[k]['icon']} {cfg.DIMENSIONS[k]['label']}"
              for k in cfg.DIMENSIONS]
    values = [dimensions.get(k) if dimensions.get(k) is not None else 0
              for k in cfg.DIMENSIONS]
    closes = values + [values[0]]
    closed_labels = labels + [labels[0]]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=closes, theta=closed_labels, fill="toself", name="Entreprise analysée",
        line=dict(color=COLOR_PRIMARY, width=2.5),
        fillcolor="rgba(34,211,197,0.20)",
        hovertemplate="%{theta}<br>Note : %{r:.0f}/100<extra></extra>",
    ))
    fig.add_trace(go.Scatterpolar(
        r=[60] * len(closed_labels), theta=closed_labels, name="Seuil de vigilance (60)",
        line=dict(color=COLOR_BAD, width=1.5, dash="dot"), fill=None,
        hoverinfo="skip",
    ))
    fig.update_layout(
        **LAYOUT_BASE, height=height,
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100], ticksuffix="",
                            gridcolor=COLOR_GRID, tickfont=dict(size=10)),
            angularaxis=dict(tickfont=dict(size=11)),
            bgcolor="rgba(0,0,0,0)",
        ),
        title=dict(text="<b>Profil de risque par dimension</b>", font=dict(size=15)),
    )
    return fig


def bar_ratio_scores(detail: pd.DataFrame, height: int = 620) -> go.Figure:
    """Notes attribuées à chaque ratio (barres horizontales colorées)."""
    d = detail.dropna(subset=["Note /100"]).copy()
    if d.empty:
        return empty_figure("Aucun ratio calculable.")
    d = d.sort_values("Note /100")
    colors = [_score_color(v) for v in d["Note /100"]]
    text = [f"{v:.0f}" for v in d["Note /100"]]
    fig = go.Figure(go.Bar(
        x=d["Note /100"], y=d["Ratio"], orientation="h",
        marker=dict(colors=color),
        text=text, textposition="outside",
        customdata=d[["Valeur", "Unité"]].to_numpy(),
        hovertemplate="<b>%{y}</b><br>Note : %{x:.0f}/100"
                      "<br>Valeur : %{customdata[0]}<extra></extra>",
    ))
    fig.add_vline(x=60, line=dict(color=COLOR_BAD, dash="dot", width=1.5),
                  annotation_text="Seuil de vigilance", annotation_position="top")
    fig.update_layout(
        **LAYOUT_BASE, height=height, showlegend=False,
        xaxis=dict(range=[0, 108], title="Note / 100", gridcolor=COLOR_GRID),
        yaxis=dict(title="", automargin=True),
        title=dict(text="<b>Notation détaillée des ratios</b>", font=dict(size=15)),
    )
    return fig


def radar_ratios_vs_benchmark(
    detail: pd.DataFrame, benchmark: dict[str, float], height: int = 430
) -> go.Figure:
    """Comparaison entreprise / repère sectoriel sur les ratios clés."""
    keys = ["liquidite_generale", "autonomie_financiere", "marge_ebe",
            "rotation_actif", "dso", "cycle_conversion"]
    spec_by_key = cfg.RATIO_BY_KEY
    labels, ents, refs = [], [], []
    for key in keys:
        spec = spec_by_key.get(key)
        if spec is None:
            continue
        row = detail[detail["Code"] == key]
        if row.empty or not is_number(row.iloc[0]["Valeur"]):
            continue
        ref = benchmark.get(key, spec.benchmark)
        if ref is None:
            continue
        labels.append(spec.label.split(" (")[0])
        ents.append(float(row.iloc[0]["Valeur"]))
        refs.append(float(ref))
    if not labels:
        return empty_figure("Repères sectoriels indisponibles pour ces ratios.")

    fig = go.Figure()
    fig.add_trace(go.Bar(x=labels, y=ents, name="Entreprise", marker_color=COLOR_PRIMARY,
                         text=[f"{v:,.2f}" for v in ents], textposition="outside"))
    fig.add_trace(go.Bar(x=labels, y=refs, name="Repère sectoriel",
                         marker_color=COLOR_NEUTRAL, opacity=0.75))
    fig.update_layout(
        **LAYOUT_BASE, height=height, barmode="group",
        xaxis=dict(tickangle=-25, automargin=True, title=""),
        yaxis=dict(title="Valeur du ratio (unités hétérogènes)", gridcolor=COLOR_GRID),
        title=dict(text="<b>Positionnement par rapport au secteur</b>", font=dict(size=15)),
    )
    return fig


# --------------------------------------------------------------------------- #
# 3. Structure financière et formation de la trésorerie
# --------------------------------------------------------------------------- #

def donuts_structure(metrics: dict, height: int = 340) -> go.Figure:
    """Répartition de l'actif et du passif en deux anneaux."""
    actif_labels = ["Immobilisations nettes", "Stocks", "Créances clients",
                    "Autres actifs circulants", "Trésorerie"]
    actif_values = [num(metrics.get(k)) for k in
                    ("immobilisations_nettes", "stocks", "creances_clients",
                     "autres_actifs_circulants", "tresorerie")]

    passif_labels = ["Capitaux propres", "Dettes financières",
                     "Dettes fournisseurs", "Dettes fiscales et sociales",
                     "Autres passifs circulants"]
    passif_values = [
        num(metrics.get("capitaux_propres")),
        num(metrics.get("dettes_financieres_lt")) + num(metrics.get("concours_bancaires")),
        num(metrics.get("dettes_fournisseurs")),
        num(metrics.get("dettes_fiscales_sociales")),
        num(metrics.get("autres_passifs_circulants")),
    ]

    fig = go.Figure()
    fig.add_trace(go.Pie(
        labels=actif_labels, values=actif_values, hole=0.55,
        domain=dict(x=[0.0, 0.48]),
        marker=dict(colors=["#1F4E79", "#2E86AB", "#5FA8D3", "#8FC0DA", "#A0C4D8"]),
        textinfo="percent", name="Actif",
        hovertemplate="<b>%{label}</b><br>%{value:,.0f}<br>%{percent}<extra></extra>",
    ))
    fig.add_trace(go.Pie(
        labels=passif_labels, values=passif_values, hole=0.55,
        domain=dict(x=[0.52, 1.0]),
        marker=dict(colors=["#2E7D32", "#B3261E", "#E8710A", "#F2A900", "#8E9AAF"]),
        textinfo="percent", name="Passif",
        hovertemplate="<b>%{label}</b><br>%{value:,.0f}<br>%{percent}<extra></extra>",
    ))
    fig.update_layout(
        **layout(
            height=height,
            legend=dict(orientation="v", y=0.5, x=1.02, font=dict(size=10)),
            title=dict(text="<b>Structure du bilan</b>", font=dict(size=15)),
        ),
        annotations=[
            dict(text="ACTIF", x=0.24, y=1.10, showarrow=False,
                 font=dict(size=13, color=COLOR_PRIMARY)),
            dict(text="PASSIF", x=0.76, y=1.10, showarrow=False,
                 font=dict(size=13, color=COLOR_PRIMARY)),
        ],
    )
    return fig


def waterfall_tresorerie(row: pd.Series, height: int = 420) -> go.Figure:
    """Formation de la trésorerie d'un exercice projeté (cascade)."""
    tresorerie_finale = num(row.get("tresorerie"))
    caf = num(row.get("caf"))
    var_bfr = num(row.get("variation_bfr"))
    capex = num(row.get("capex"))
    remb = num(row.get("remboursement_dette"))
    div = num(row.get("dividendes"))
    initiale = tresorerie_finale - caf + var_bfr + capex + remb + div

    labels = ["Trésorerie d'ouverture", "CAF", "Variation BFR",
              "Investissements", "Remboursement dette", "Dividendes",
              "Trésorerie de clôture"]
    values = [initiale, caf, -var_bfr, -capex, -remb, -div, None]
    measures = ["absolute", "relative", "relative", "relative", "relative",
                "relative", "total"]

    fig = go.Figure(go.Waterfall(
        orientation="v", measure=measures, x=labels, y=values,
        text=[f"{v:,.0f}" if v is not None else "" for v in values],
        textposition="outside",
        connector=dict(line=dict(color=COLOR_GRID)),
        increasing=dict(marker_color=COLOR_GOOD),
        decreasing=dict(marker_color=COLOR_BAD),
        totals=dict(marker_color=COLOR_PRIMARY),
        hovertemplate="<b>%{x}</b><br>%{y:,.0f}<extra></extra>",
    ))
    fig.update_layout(
        **LAYOUT_BASE, height=height, showlegend=False,
        xaxis=dict(tickangle=-20, automargin=True),
        yaxis=dict(title="Montant", gridcolor=COLOR_GRID, zeroline=True,
                   zerolinecolor=COLOR_NEUTRAL),
        title=dict(text=f"<b>Formation de la trésorerie — exercice {int(num(row.get('annee')))}</b>",
                   font=dict(size=15)),
    )
    return fig


def bar_bfr_composantes(metrics: dict, height: int = 380) -> go.Figure:
    """Décomposition du besoin en fonds de roulement."""
    postes_positifs = {
        "Stocks": num(metrics.get("stocks")),
        "Créances clients": num(metrics.get("creances_clients")),
        "Autres actifs circulants": num(metrics.get("autres_actifs_circulants")),
    }
    postes_negatifs = {
        "Dettes fournisseurs": -num(metrics.get("dettes_fournisseurs")),
        "Dettes fiscales et sociales": -num(metrics.get("dettes_fiscales_sociales")),
        "Autres passifs circulants": -num(metrics.get("autres_passifs_circulants")),
    }
    labels = list(postes_positifs) + list(postes_negatifs) + ["BFR"]
    values = list(postes_positifs.values()) + list(postes_negatifs.values()) + \
        [num(metrics.get("bfr"))]
    measures = ["relative"] * (len(postes_positifs) + len(postes_negatifs)) + ["total"]

    fig = go.Figure(go.Waterfall(
        orientation="v", measure=measures, x=labels, y=values,
        text=[f"{v:,.0f}" for v in values], textposition="outside",
        connector=dict(line=dict(color=COLOR_GRID)),
        increasing=dict(marker_color=COLOR_WARN),
        decreasing=dict(marker_color=COLOR_GOOD),
        totals=dict(marker_color=COLOR_PRIMARY),
        hovertemplate="<b>%{x}</b><br>%{y:,.0f}<extra></extra>",
    ))
    fig.update_layout(
        **LAYOUT_BASE, height=height, showlegend=False,
        xaxis=dict(tickangle=-20, automargin=True),
        yaxis=dict(title="Montant", gridcolor=COLOR_GRID, zeroline=True,
                   zerolinecolor=COLOR_NEUTRAL),
        title=dict(text="<b>Décomposition du BFR d'exploitation</b>", font=dict(size=15)),
    )
    return fig


# --------------------------------------------------------------------------- #
# 4. Trajectoires et scénarios
# --------------------------------------------------------------------------- #

def line_projection(
    df: pd.DataFrame,
    columns: list[str],
    labels: Optional[dict[str, str]] = None,
    title: str = "Trajectoire projetée",
    height: int = 400,
    y_title: str = "",
    y_format: str = ",.0f",
) -> go.Figure:
    """Évolution d'une ou plusieurs grandeurs dans le temps."""
    if df is None or df.empty:
        return empty_figure()
    labels = labels or {}
    fig = go.Figure()
    for i, col in enumerate(columns):
        if col not in df.columns:
            continue
        fig.add_trace(go.Scatter(
            x=df["annee"], y=df[col], mode="lines+markers",
            name=labels.get(col, col),
            line=dict(width=3, color=SEQUENCE[i % len(SEQUENCE)]),
            marker=dict(size=8),
            hovertemplate="Exercice %{x}<br>%{y:" + y_format + "}<extra>" +
                          labels.get(col, col) + "</extra>",
        ))
    fig.update_layout(
        **LAYOUT_BASE, height=height,
        xaxis=dict(title="Exercice", dtick=1, gridcolor=COLOR_GRID),
        yaxis=dict(title=y_title, gridcolor=COLOR_GRID),
        title=dict(text=f"<b>{title}</b>", font=dict(size=15)),
        hovermode="x unified",
    )
    return fig


def line_trajectoire_score(df: pd.DataFrame, height: int = 380) -> go.Figure:
    """Trajectoire du score de solidité avec les zones de risque."""
    if df is None or df.empty:
        return empty_figure()
    fig = go.Figure()
    for c in cfg.RISK_CLASSES:
        fig.add_hrect(y0=c["min"], y1=min(c["max"], 100), fillcolor=c["color"],
                      opacity=0.10, line_width=0, layer="below")
    fig.add_trace(go.Scatter(
        x=df["annee"], y=df["score"], mode="lines+markers+text",
        text=[f"{num(v):.0f}" for v in df["score"]],
        textposition="top center",
        name="Score",
        line=dict(width=3.5, color=COLOR_PRIMARY),
        marker=dict(size=11, color=[_gauge_color(num(v)) for v in df["score"]],
                    line=dict(width=1.5, color="white")),
        hovertemplate="Exercice %{x}<br>Score : %{y:.1f}/100<extra></extra>",
    ))
    fig.update_layout(
        **LAYOUT_BASE, height=height, showlegend=False,
        xaxis=dict(title="Exercice", dtick=1, gridcolor=COLOR_GRID),
        yaxis=dict(title="Score / 100", range=[0, 100], gridcolor=COLOR_GRID),
        title=dict(text="<b>Trajectoire du score de solidité financière</b>",
                   font=dict(size=15)),
    )
    return fig


def bar_tresorerie_projection(df: pd.DataFrame, height: int = 400) -> go.Figure:
    """Trésorerie et BFR projetés, avec repérage du franchissement de zéro."""
    if df is None or df.empty:
        return empty_figure()
    colors = [COLOR_BAD if num(v) < 0 else COLOR_SECONDARY for v in df["tresorerie"]]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["annee"], y=df["bfr"], name="BFR", marker_color=COLOR_WARN, opacity=0.55,
        hovertemplate="Exercice %{x}<br>BFR : %{y:,.0f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df["annee"], y=df["tresorerie"], name="Trésorerie",
        mode="lines+markers",
        line=dict(color=COLOR_PRIMARY, width=3),
        marker=dict(size=11, color=colors, line=dict(width=1.5, color="white")),
        hovertemplate="Exercice %{x}<br>Trésorerie : %{y:,.0f}<extra></extra>",
    ))
    fig.add_hline(y=0, line=dict(color=COLOR_BAD, dash="dash", width=1.5),
                  annotation_text="Rupture de trésorerie",
                  annotation_position="bottom right")
    fig.update_layout(
        **LAYOUT_BASE, height=height, barmode="overlay",
        xaxis=dict(title="Exercice", dtick=1, gridcolor=COLOR_GRID),
        yaxis=dict(title="Montant", gridcolor=COLOR_GRID),
        title=dict(text="<b>Trésorerie et BFR projetés</b>", font=dict(size=15)),
    )
    return fig


def line_scenarios(
    scenarios: dict[str, pd.DataFrame],
    column: str,
    label: str = "Score",
    height: int = 400,
    hline: Optional[float] = None,
) -> go.Figure:
    """Comparaison des trajectoires par scénario."""
    fig = go.Figure()
    palette = {"Base": COLOR_SECONDARY, "Pessimiste": COLOR_BAD,
               "Optimiste": COLOR_GOOD, "Personnalisé": "#7B1FA2"}
    for i, (name, df) in enumerate(scenarios.items()):
        if df is None or df.empty or column not in df.columns:
            continue
        fig.add_trace(go.Scatter(
            x=df["annee"], y=df[column], mode="lines+markers", name=name,
            line=dict(width=3, color=palette.get(name, SEQUENCE[i % len(SEQUENCE)]),
                      dash="dash" if name == "Personnalisé" else "solid"),
            marker=dict(size=8),
            hovertemplate="Exercice %{x}<br>" + label + " : %{y:,.1f}<extra>" + name + "</extra>",
        ))
    if hline is not None:
        fig.add_hline(y=hline, line=dict(color=COLOR_NEUTRAL, dash="dot"),
                      annotation_text=f"Seuil {hline:g}", annotation_position="bottom right")
    fig.update_layout(
        **LAYOUT_BASE, height=height,
        xaxis=dict(title="Exercice", dtick=1, gridcolor=COLOR_GRID),
        yaxis=dict(title=label, gridcolor=COLOR_GRID),
        title=dict(text=f"<b>Comparaison des scénarios — {label}</b>", font=dict(size=15)),
        hovermode="x unified",
    )
    return fig


def heatmap_ratio_scores(df: pd.DataFrame, height: int = 560) -> go.Figure:
    """Carte des notes par ratio et par exercice projeté."""
    if df is None or df.empty or "ratio_scores" not in df.columns:
        return empty_figure()
    labels = [f"{cfg.DIMENSIONS[s.dimension]['icon']} {s.label.split(' (')[0]}"
              for s in cfg.RATIO_SPECS]
    keys = [s.key for s in cfg.RATIO_SPECS]
    years = [int(num(a)) for a in df["annee"]]

    z = []
    for key in keys:
        ligne = []
        for _, row in df.iterrows():
            scores = row.get("ratio_scores") or {}
            value = scores.get(key)
            ligne.append(value if is_number(value) else None)
        z.append(ligne)

    fig = go.Figure(go.Heatmap(
        z=z, x=years, y=labels,
        colorscale=[[0.0, COLOR_BAD], [0.35, "#E8710A"], [0.6, COLOR_WARN],
                    [0.8, "#7CB342"], [1.0, COLOR_GOOD]],
        zmin=0, zmax=100, xgap=2, ygap=2,
        colorbar=dict(title="Note", ticksuffix=""),
        hovertemplate="Exercice %{x}<br>%{y}<br>Note : %{z:.0f}/100<extra></extra>",
    ))
    fig.update_layout(
        **LAYOUT_BASE, height=height,
        xaxis=dict(title="Exercice", dtick=1, side="top"),
        yaxis=dict(autorange="reversed", automargin=True),
        title=dict(text="<b>Carte des notes par ratio et par exercice</b>",
                   font=dict(size=15)),
    )
    return fig


def radar_scenarios(scenarios: dict[str, pd.DataFrame], height: int = 400) -> go.Figure:
    """Comparaison des notes par ratio entre scénarios (dernier exercice)."""
    rows = []
    keys: list[str] = []
    labels: list[str] = []
    for name, df in scenarios.items():
        if df is None or df.empty or "ratio_scores" not in df.columns:
            continue
        scores = df.iloc[-1].get("ratio_scores") or {}
        if not keys:
            keys = [k for k in scores if k in cfg.RATIO_BY_KEY]
            labels = [cfg.RATIO_BY_KEY[k].label.split(" (")[0] for k in keys]
        rows.append((name, scores))
    if not rows or not keys:
        return empty_figure()

    palette = {"Base": COLOR_SECONDARY, "Pessimiste": COLOR_BAD,
               "Optimiste": COLOR_GOOD, "Personnalisé": "#7B1FA2"}
    fig = go.Figure()
    for i, (name, scores) in enumerate(rows):
        values = [scores.get(k) or 0 for k in keys]
        close_lab = labels + [labels[0]]
        close_val = values + [values[0]]
        fig.add_trace(go.Scatterpolar(
            r=close_val, theta=close_lab, name=name, fill="toself",
            opacity=0.45,
            line=dict(color=palette.get(name, SEQUENCE[i % len(SEQUENCE)]), width=2),
        ))
    fig.update_layout(
        **LAYOUT_BASE, height=height,
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100], gridcolor=COLOR_GRID,
                            tickfont=dict(size=10)),
            angularaxis=dict(tickfont=dict(size=9)),
            bgcolor="rgba(0,0,0,0)",
        ),
        title=dict(text="<b>Profil de notation comparé — dernier exercice projeté</b>",
                   font=dict(size=15)),
    )
    return fig


def bar_scenario_kpis(scenarios: dict[str, pd.DataFrame], annee_cible: int,
                      height: int = 400) -> go.Figure:
    """Comparaison des indicateurs clés sur un exercice donné, par scénario."""
    indicateurs = [
        ("chiffre_affaires", "Chiffre d'affaires"),
        ("ebe", "EBE"),
        ("resultat_net", "Résultat net"),
        ("tresorerie", "Trésorerie"),
    ]
    noms, series = [], {label: [] for _, label in indicateurs}
    for name, df in scenarios.items():
        if df is None or df.empty:
            continue
        ligne = df[df["annee"] == annee_cible]
        if ligne.empty:
            ligne = df.tail(1)
        row = ligne.iloc[0]
        noms.append(name)
        for col, label in indicateurs:
            series[label].append(num(row.get(col)))
    if not noms:
        return empty_figure()

    fig = go.Figure()
    for i, (_, label) in enumerate(indicateurs):
        fig.add_trace(go.Bar(
            x=noms, y=series[label], name=label,
            marker_color=SEQUENCE[i % len(SEQUENCE)],
            text=[f"{v / 1000:,.0f}k" for v in series[label]],
            textposition="outside",
            hovertemplate="%{x}<br>" + label + " : %{y:,.0f}<extra></extra>",
        ))
    fig.update_layout(
        **LAYOUT_BASE, height=height, barmode="group",
        xaxis=dict(title=""),
        yaxis=dict(title=f"Exercice {annee_cible}", gridcolor=COLOR_GRID),
        title=dict(text=f"<b>Indicateurs clés par scénario — exercice {annee_cible}</b>",
                   font=dict(size=15)),
    )
    return fig


# --------------------------------------------------------------------------- #
# 5. Modèle d'apprentissage
# --------------------------------------------------------------------------- #

def bar_contributions(df: pd.DataFrame, height: int = 420,
                      top_n: int = 10) -> go.Figure:
    """Contribution des variables à la probabilité de défaut (modèle ML)."""
    if df is None or df.empty:
        return empty_figure()
    d = df.head(top_n).sort_values("Contribution")
    colors = [COLOR_BAD if v > 0 else COLOR_GOOD for v in d["Contribution"]]
    fig = go.Figure(go.Bar(
        x=d["Contribution"], y=d["Variable"], orientation="h",
        marker=dict(color=colors),
        hovertemplate="<b>%{y}</b><br>Contribution : %{x:.3f}<extra></extra>",
    ))
    fig.add_vline(x=0, line=dict(color=COLOR_NEUTRAL, width=1))
    fig.update_layout(
        **LAYOUT_BASE, height=height, showlegend=False,
        xaxis=dict(title="Contribution au risque (rouge = aggrave, vert = atténue)",
                   gridcolor=COLOR_GRID),
        yaxis=dict(automargin=True),
        title=dict(text="<b>Moteurs de la probabilité de défaut (modèle)</b>",
                   font=dict(size=15)),
    )
    return fig


def bar_feature_importance(df: pd.DataFrame, height: int = 420,
                           top_n: int = 12) -> go.Figure:
    """Importance globale des variables dans le modèle d'apprentissage."""
    if df is None or df.empty:
        return empty_figure("Modèle d'apprentissage non entraîné.")
    d = df.head(top_n).sort_values("Importance")
    fig = go.Figure(go.Bar(
        x=d["Importance"], y=d["Variable"], orientation="h",
        marker_color=COLOR_SECONDARY,
        hovertemplate="<b>%{y}</b><br>Importance : %{x:.3f}<extra></extra>",
    ))
    fig.update_layout(
        **LAYOUT_BASE, height=height, showlegend=False,
        xaxis=dict(title="Importance relative", gridcolor=COLOR_GRID),
        yaxis=dict(automargin=True),
        title=dict(text="<b>Variables les plus déterminantes du modèle</b>",
                   font=dict(size=15)),
    )
    return fig


# --------------------------------------------------------------------------- #
# 6. Portefeuille
# --------------------------------------------------------------------------- #

def scatter_portefeuille(df: pd.DataFrame, height: int = 500) -> go.Figure:
    """Cartographie du portefeuille : score vs taille, colorée par classe."""
    if df is None or df.empty:
        return empty_figure("Aucune entreprise dans le portefeuille.")
    fig = go.Figure()
    for c in reversed(cfg.RISK_CLASSES):
        sous = df[df["classe"] == c["code"]]
        if sous.empty:
            continue
        fig.add_trace(go.Scatter(
            x=sous["score"], y=sous["chiffre_affaires"],
            mode="markers+text", name=f"Classe {c['code']} — {c['label']}",
            text=sous["entreprise"], textposition="top center",
            textfont=dict(size=9),
            marker=dict(
                size=[12 + 26 * math.sqrt(max(num(v), 0) / max(num(df["total_actif"].max()), 1))
                      for v in sous["total_actif"]],
                color=c["color"], opacity=0.78,
                line=dict(width=1.2, color="white"),
            ),
            hovertemplate="<b>%{text}</b><br>Score : %{x:.1f}/100"
                          "<br>CA : %{y:,.0f}<extra></extra>",
        ))
    fig.add_vline(x=50, line=dict(color=COLOR_BAD, dash="dot"),
                  annotation_text="Seuil de vigilance", annotation_position="top")
    fig.update_layout(
        **LAYOUT_BASE, height=height,
        xaxis=dict(title="Score de solidité / 100", range=[0, 100], gridcolor=COLOR_GRID),
        yaxis=dict(title="Chiffre d'affaires", type="log", gridcolor=COLOR_GRID),
        title=dict(text="<b>Cartographie du portefeuille</b>", font=dict(size=15)),
    )
    return fig


def bar_portefeuille_scores(df: pd.DataFrame, height: int = 480) -> go.Figure:
    """Classement des entreprises du portefeuille par score."""
    if df is None or df.empty:
        return empty_figure("Aucune entreprise dans le portefeuille.")
    d = df.sort_values("score")
    fig = go.Figure(go.Bar(
        x=d["score"], y=d["entreprise"], orientation="h",
        marker=dict(color=[_gauge_color(num(v)) for v in d["score"]]),
        text=[f"{num(v):.0f}" for v in d["score"]], textposition="outside",
        customdata=d[["classe", "pd_combinee"]].to_numpy() if "pd_combinee" in d.columns
        else None,
        hovertemplate="<b>%{y}</b><br>Score : %{x:.1f}/100<extra></extra>",
    ))
    for c in cfg.RISK_CLASSES:
        if c["min"] in (0, 35, 50, 65, 80):
            fig.add_vline(x=c["min"], line=dict(color=COLOR_GRID, width=1))
    fig.update_layout(
        **LAYOUT_BASE, height=height, showlegend=False,
        xaxis=dict(title="Score / 100", range=[0, 105], gridcolor=COLOR_GRID),
        yaxis=dict(automargin=True),
        title=dict(text="<b>Classement du portefeuille</b>", font=dict(size=15)),
    )
    return fig


def indicator_evolution(history: pd.DataFrame, column: str, label: str,
                        height: int = 320) -> go.Figure:
    """Évolution historique d'un indicateur (par entreprise)."""
    if history is None or history.empty or column not in history.columns:
        return empty_figure()
    fig = go.Figure()
    if "entreprise" in history.columns and history["entreprise"].nunique() > 1:
        for i, (nom, groupe) in enumerate(history.groupby("entreprise")):
            fig.add_trace(go.Scatter(
                x=groupe["annee"], y=groupe[column], mode="lines+markers", name=nom,
                line=dict(width=2.5, color=SEQUENCE[i % len(SEQUENCE)]),
            ))
    else:
        fig.add_trace(go.Scatter(
            x=history["annee"], y=history[column], mode="lines+markers",
            line=dict(width=3, color=COLOR_PRIMARY),
        ))
    fig.update_layout(
        **LAYOUT_BASE, height=height,
        xaxis=dict(title="Exercice", dtick=1, gridcolor=COLOR_GRID),
        yaxis=dict(title=label, gridcolor=COLOR_GRID),
        title=dict(text=f"<b>Évolution — {label}</b>", font=dict(size=15)),
    )
    return fig
