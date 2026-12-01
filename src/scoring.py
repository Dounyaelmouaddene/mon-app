"""
RiskPilot - moteur de notation du risque.

Trois briques complémentaires :

1. **Notation par bandes** : chaque ratio est converti en une note de 0 à 100
   selon les seuils de :data:`src.config.RATIO_SPECS`.
2. **Score expert** : agrégation pondérée des notes par dimension, puis
   application des malus liés aux signaux faibles qualitatifs.
3. **Probabilité de défaut combinée** : moyenne pondérée du moteur expert, du
   Z'-Score d'Altman et, si disponible, du modèle d'apprentissage automatique.

Toutes les fonctions de ce module sont pures : elles prennent un dictionnaire de
saisie et rendent un objet de résultat, ce qui les rend testables hors Streamlit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional

import pandas as pd

from . import config as cfg
from .ratios import compute_aggregates, compute_ratios, compute_altman, is_number, num


# --------------------------------------------------------------------------- #
# Notation par bandes
# --------------------------------------------------------------------------- #

def band_score(value: Any, bands: list[tuple[float, float]]) -> Optional[float]:
    """
    Note un ratio de 0 à 100 selon ``bands`` = liste de (borne supérieure, note)
    triée par bornes croissantes.
    """
    if not is_number(value):
        return None
    v = float(value)
    for threshold, score in bands:
        if v <= threshold:
            return float(score)
    return float(bands[-1][1])


def score_ratios(ratios: dict) -> dict[str, Optional[float]]:
    """Note chaque ratio suivi ; ``None`` si le ratio n'est pas calculable."""
    out: dict[str, Optional[float]] = {}
    for spec in cfg.RATIO_SPECS:
        out[spec.key] = band_score(ratios.get(spec.key), spec.bands)
    return out


def score_dimensions(
    ratio_scores: dict[str, Optional[float]]
) -> dict[str, Optional[float]]:
    """Agrège les notes de ratios en notes par dimension (moyenne pondérée)."""
    dims: dict[str, Optional[float]] = {}
    for dim_key, dim in cfg.DIMENSIONS.items():
        specs = [s for s in cfg.RATIO_SPECS if s.dimension == dim_key]
        total_w = 0.0
        acc = 0.0
        for spec in specs:
            s = ratio_scores.get(spec.key)
            if s is None:
                continue
            acc += s * spec.weight
            total_w += spec.weight
        dims[dim_key] = round(acc / total_w, 1) if total_w > 0 else None
    return dims


# --------------------------------------------------------------------------- #
# Probabilité de défaut
# --------------------------------------------------------------------------- #

#: Points d'ancrage (score expert -> probabilité de défaut).
_PD_ANCHORS: list[tuple[float, float]] = [
    (10.0, 0.45),
    (17.5, 0.35),
    (42.5, 0.18),
    (57.5, 0.08),
    (72.5, 0.035),
    (90.0, 0.012),
    (100.0, 0.008),
]


def score_to_pd(score: float) -> float:
    """Convertit un score 0-100 en probabilité de défaut (interpolation log-linéaire)."""
    score = float(min(max(score, 0.0), 100.0))
    anchors = _PD_ANCHORS
    if score <= anchors[0][0]:
        return anchors[0][1]
    if score >= anchors[-1][0]:
        return anchors[-1][1]
    for (s0, p0), (s1, p1) in zip(anchors, anchors[1:]):
        if s0 <= score <= s1:
            t = (score - s0) / (s1 - s0)
            # interpolation géométrique (plus réaliste sur des probabilités faibles)
            return round(math.exp(math.log(p0) + t * (math.log(p1) - math.log(p0))), 4)
    return anchors[-1][1]


def risk_class(score: float) -> dict:
    """Retourne la classe de risque (A à E) correspondant au score."""
    for c in cfg.RISK_CLASSES:
        if c["min"] <= score < c["max"]:
            return c
    return cfg.RISK_CLASSES[0] if score < 35 else cfg.RISK_CLASSES[-1]


def combine_pd(
    pd_expert: Optional[float],
    pd_altman: Optional[float] = None,
    pd_ml: Optional[float] = None,
) -> tuple[Optional[float], dict[str, float]]:
    """Combine les moteurs disponibles en renormalisant les poids."""
    parts = {"expert": pd_expert, "altman": pd_altman, "ml": pd_ml}
    weights_used: dict[str, float] = {}
    acc = 0.0
    total_w = 0.0
    for engine, pd_value in parts.items():
        if pd_value is None or not is_number(pd_value):
            continue
        w = cfg.ENGINE_WEIGHTS.get(engine, 0.0)
        if w <= 0:
            continue
        acc += w * float(pd_value)
        total_w += w
        weights_used[engine] = w
    if total_w == 0:
        return None, {}
    return round(acc / total_w, 4), {k: round(v / total_w, 3) for k, v in weights_used.items()}


# --------------------------------------------------------------------------- #
# Structure de résultat
# --------------------------------------------------------------------------- #

@dataclass
class ScoreResult:
    score: float
    score_before_penalties: float
    dimensions: dict[str, Optional[float]]
    ratio_scores: dict[str, Optional[float]]
    penalties: list[tuple[str, float, str]] = field(default_factory=list)
    cls: dict = field(default_factory=dict)
    pd_expert: float = 0.0
    rat_valid: int = 0
    rat_total: int = 0

    @property
    def grade(self) -> str:
        return self.cls.get("code", "?")

    def detail_frame(self, ratios: dict) -> pd.DataFrame:
        """Tableau détaillé ratio par ratio (valeur, note, pondération)."""
        rows = []
        for spec in cfg.RATIO_SPECS:
            value = ratios.get(spec.key)
            score = self.ratio_scores.get(spec.key)
            rows.append(
                {
                    "Dimension": f"{cfg.DIMENSIONS[spec.dimension]['icon']} "
                    f"{cfg.DIMENSIONS[spec.dimension]['label']}",
                    "Ratio": spec.label,
                    "Code": spec.key,
                    "Valeur": value,
                    "Unité": spec.unit,
                    "Note /100": score,
                    "Poids": spec.weight,
                    "Référence marché": spec.benchmark,
                    "Lecture": spec.help,
                }
            )
        return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Calcul du score
# --------------------------------------------------------------------------- #

def compute_score(
    data: dict,
    ratios: Optional[dict] = None,
    prev_ca: Any = None,
    ratio_overrides: Optional[dict] = None,
) -> ScoreResult:
    """
    Calcule le score expert complet.

    ``ratio_overrides`` permet de simuler l'effet d'une action corrective
    (ex. ``{"dso": 45}``) sans modifier les données saisies : c'est ce que
    utilise le module :mod:`src.actions` pour chiffrer le gain potentiel.
    """
    if ratios is None:
        ratios = compute_ratios(data, prev_ca=prev_ca)
    if ratio_overrides:
        ratios = dict(ratios)
        ratios.update(ratio_overrides)

    ratio_scores = score_ratios(ratios)
    dimensions = score_dimensions(ratio_scores)

    total_w = 0.0
    acc = 0.0
    for dim_key, dim_score in dimensions.items():
        if dim_score is None:
            continue
        w = cfg.DIMENSIONS[dim_key]["weight"]
        acc += dim_score * w
        total_w += w
    base = round(acc / total_w, 1) if total_w > 0 else 0.0

    penalties: list[tuple[str, float, str]] = []
    for key, weight in cfg.SIGNAL_WEIGHTS.items():
        if data.get(key):
            label = cfg.FIELD_LABELS.get(key, key)
            penalties.append((label, weight, "Signal faible déclaré"))
    penalties.extend(cfg.signal_penalties(data))

    total_penalty = sum(p[1] for p in penalties)
    score = round(max(0.0, min(100.0, base - total_penalty)), 1)

    valid = sum(1 for v in ratio_scores.values() if v is not None)
    return ScoreResult(
        score=score,
        score_before_penalties=base,
        dimensions=dimensions,
        ratio_scores=ratio_scores,
        penalties=penalties,
        cls=risk_class(score),
        pd_expert=score_to_pd(score),
        rat_valid=valid,
        rat_total=len(cfg.RATIO_SPECS),
    )


# --------------------------------------------------------------------------- #
# Alertes automatiques
# --------------------------------------------------------------------------- #

LEVEL_ORDER = {"critique": 0, "eleve": 1, "moyen": 2, "info": 3}
LEVEL_LABEL = {
    "critique": "🔴 Critique",
    "eleve": "🟠 Élevé",
    "moyen": "🟡 Modéré",
    "info": "🔵 Information",
}
LEVEL_COLOR = {
    "critique": "#B3261E",
    "eleve": "#E8710A",
    "moyen": "#F2A900",
    "info": "#1A73E8",
}


def compute_alerts(metrics: dict, ratios: dict, altman: Optional[dict] = None) -> pd.DataFrame:
    """Détecte les franchissements de seuils et anomalies structurelles."""
    rows: list[dict] = []

    for key, rule in cfg.ALERT_THRESHOLDS.items():
        value = metrics.get(key)
        if value is None:
            value = ratios.get(key)
        if not is_number(value):
            continue
        v = float(value)
        breached = v < rule["value"] if rule["op"] == "<" else v > rule["value"]
        if breached:
            rows.append(
                {
                    "Niveau": rule["level"],
                    "Alerte": rule["msg"],
                    "Indicateur": key,
                    "Valeur": v,
                    "Seuil": rule["value"],
                    "Opérateur": rule["op"],
                }
            )

    # Contrôle d'équilibre du bilan
    ecart = metrics.get("ecart_bilan")
    if is_number(ecart) and abs(float(ecart)) > max(1000.0, 0.01 * abs(num(metrics.get("total_actif"), 1.0))):
        rows.append(
            {
                "Niveau": "info",
                "Alerte": "Le bilan saisi n'est pas équilibré (actif ≠ passif) : "
                "vérifiez les postes ou ajustez les « autres passifs circulants ».",
                "Indicateur": "ecart_bilan",
                "Valeur": float(ecart),
                "Seuil": 0.0,
                "Opérateur": "=",
            }
        )

    if altman and is_number(altman.get("z_prime")):
        z = float(altman["z_prime"])
        if z < 1.23:
            rows.append({
                "Niveau": "critique",
                "Alerte": f"Altman Z'-Score = {z:.2f} : zone de détresse financière.",
                "Indicateur": "altman_z", "Valeur": z, "Seuil": 1.23, "Opérateur": "<",
            })
        elif z < 2.90:
            rows.append({
                "Niveau": "moyen",
                "Alerte": f"Altman Z'-Score = {z:.2f} : zone grise, vigilance requise.",
                "Indicateur": "altman_z", "Valeur": z, "Seuil": 2.90, "Opérateur": "<",
            })

    df = pd.DataFrame(rows)
    if not df.empty:
        df["_ordre"] = df["Niveau"].map(LEVEL_ORDER).fillna(9)
        df = df.sort_values("_ordre").drop(columns="_ordre").reset_index(drop=True)
    return df


def alerts_for_display(alerts: pd.DataFrame) -> list[dict]:
    """Convertit le tableau d'alertes en liste de dictionnaires prêts à afficher."""
    if alerts is None or alerts.empty:
        return []
    out = []
    for _, row in alerts.iterrows():
        level = row["Niveau"]
        out.append(
            {
                "level": level,
                "label": LEVEL_LABEL.get(level, level),
                "color": LEVEL_COLOR.get(level, "#666"),
                "message": row["Alerte"],
                "indicator": row["Indicateur"],
                "value": row["Valeur"],
            }
        )
    return out
