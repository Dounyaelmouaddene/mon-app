"""
RiskPilot - module d'apprentissage automatique (optionnel).

Objectif : fournir une **probabilité de défaut** complémentaire au scoring expert.

Deux modes d'entraînement :

* **Démonstration** : un jeu de données synthétique est généré par un modèle
  logistique latent (variables latentes de santé financière -> ratios observés
  bruités -> étiquette de défaut). Il permet d'utiliser l'outil immédiatement,
  sans données historiques. **Ce n'est pas un modèle de production.**
* **Données réelles** : si vous disposez d'un historique d'entreprises
  défaillantes / saines (une ligne par entreprise et par exercice, colonnes =
  codes de ratios + colonne ``defaut`` = 1/0), l'outil réentraîne le modèle
  sur vos données.

Le module n'importe ``scikit-learn`` qu'à l'appel, afin que l'application
reste utilisable (mode expert seul) si la bibliothèque n'est pas installée.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np
import pandas as pd

from . import config as cfg
from .ratios import compute_aggregates, compute_ratios, is_number, num

# --------------------------------------------------------------------------- #
# Variables explicatives
# --------------------------------------------------------------------------- #

FEATURES: list[str] = [
    "liquidite_generale",
    "liquidite_immediate",
    "tresorerie_jours_ca",
    "bfr_jours_ca",
    "autonomie_financiere",
    "levier_dettes_fin_cp",
    "capacite_remboursement",
    "poids_dettes_financieres",
    "marge_ebe",
    "marge_nette",
    "roe",
    "roce",
    "dso",
    "dio",
    "dpo",
    "cycle_conversion",
    "rotation_actif",
    "croissance_ca",
    "log_actif",
]

BOUNDS: dict[str, tuple[float, float]] = {
    "liquidite_generale": (-2.0, 8.0),
    "liquidite_immediate": (-2.0, 6.0),
    "tresorerie_jours_ca": (-180.0, 365.0),
    "bfr_jours_ca": (-365.0, 500.0),
    "autonomie_financiere": (-1.5, 1.2),
    "levier_dettes_fin_cp": (-10.0, 20.0),
    "capacite_remboursement": (-10.0, 25.0),
    "poids_dettes_financieres": (-0.5, 1.5),
    "marge_ebe": (-2.0, 0.8),
    "marge_nette": (-2.0, 0.8),
    "roe": (-5.0, 3.0),
    "roce": (-2.0, 1.5),
    "dso": (0.0, 500.0),
    "dio": (0.0, 800.0),
    "dpo": (0.0, 500.0),
    "cycle_conversion": (-400.0, 900.0),
    "rotation_actif": (0.0, 10.0),
    "croissance_ca": (-1.0, 2.0),
    "log_actif": (7.0, 24.0),
}

FEATURE_LABELS: dict[str, str] = {
    "liquidite_generale": "Liquidité générale",
    "liquidite_immediate": "Liquidité immédiate",
    "tresorerie_jours_ca": "Trésorerie (jours de CA)",
    "bfr_jours_ca": "BFR (jours de CA)",
    "autonomie_financiere": "Autonomie financière",
    "levier_dettes_fin_cp": "Levier d'endettement",
    "capacite_remboursement": "Capacité de remboursement",
    "poids_dettes_financieres": "Poids dettes financières",
    "marge_ebe": "Marge d'EBE",
    "marge_nette": "Marge nette",
    "roe": "ROE",
    "roce": "ROCE",
    "dso": "DSO",
    "dio": "DIO",
    "dpo": "DPO",
    "cycle_conversion": "Cycle de conversion",
    "rotation_actif": "Rotation de l'actif",
    "croissance_ca": "Croissance du CA",
    "log_actif": "Taille (log actif)",
}


def clip_feature(name: str, value: Any) -> float:
    lo, hi = BOUNDS.get(name, (-1e9, 1e9))
    if not is_number(value):
        return float("nan")
    return float(min(max(float(value), lo), hi))


def features_from_ratios(ratios: dict) -> pd.DataFrame:
    """Construit la ligne de variables explicatives d'une entreprise observée."""
    agg = ratios.get("_aggregates") or {}
    total_actif = num(agg.get("total_actif"))
    log_actif = math.log(total_actif) if total_actif > 0 else float("nan")

    row = {f: clip_feature(f, ratios.get(f)) for f in FEATURES if f != "log_actif"}
    row["log_actif"] = clip_feature("log_actif", log_actif)
    return pd.DataFrame([row], columns=FEATURES)


# --------------------------------------------------------------------------- #
# Jeu de données de démonstration
# --------------------------------------------------------------------------- #

def generate_synthetic_dataset(n_samples: int = 8000, seed: int = 42) -> pd.DataFrame:
    """
    Génère un jeu de données synthétique de défaillances.

    Le processus : une variable latente de santé financière ``h`` pilote à la
    fois les ratios observés (avec bruit) et la probabilité de défaut.
    """
    rng = np.random.default_rng(seed)

    h = rng.normal(0.0, 1.0, n_samples)                       # santé latente
    bruit = rng.normal(0.0, 1.0, n_samples)

    data: dict[str, np.ndarray] = {}
    data["autonomie_financiere"] = 0.30 + 0.09 * h + rng.normal(0, 0.09, n_samples)
    data["marge_ebe"] = 0.07 + 0.040 * h + rng.normal(0, 0.035, n_samples)
    data["marge_nette"] = 0.45 * data["marge_ebe"] - 0.005 + rng.normal(0, 0.02, n_samples)
    data["roe"] = 2.2 * data["marge_nette"] + rng.normal(0, 0.05, n_samples)
    data["roce"] = (0.80 * data["marge_ebe"] + 0.10 * data["autonomie_financiere"]
                    + rng.normal(0, 0.025, n_samples))
    data["liquidite_generale"] = 1.40 + 0.35 * h + rng.normal(0, 0.28, n_samples)
    data["liquidite_immediate"] = 0.70 + 0.24 * h + rng.normal(0, 0.22, n_samples)
    data["levier_dettes_fin_cp"] = np.clip(
        1.20 - 0.45 * h + rng.normal(0, 0.45, n_samples), 0.02, None
    )
    data["capacite_remboursement"] = np.clip(
        3.40 - 1.10 * h + rng.normal(0, 0.90, n_samples), 0.05, None
    )
    data["poids_dettes_financieres"] = np.clip(
        0.26 - 0.05 * h + rng.normal(0, 0.09, n_samples), 0.0, None
    )
    data["tresorerie_jours_ca"] = 25.0 + 16.0 * h + rng.normal(0, 12.0, n_samples)
    data["bfr_jours_ca"] = 60.0 - 12.0 * h + rng.normal(0, 22.0, n_samples)
    data["dso"] = np.clip(55.0 - 9.0 * h + rng.normal(0, 16.0, n_samples), 5.0, None)
    data["dio"] = np.clip(55.0 - 7.0 * h + rng.normal(0, 22.0, n_samples), 0.0, None)
    data["dpo"] = np.clip(50.0 + 5.0 * h + rng.normal(0, 16.0, n_samples), 5.0, None)
    data["cycle_conversion"] = data["dso"] + data["dio"] - data["dpo"]
    data["rotation_actif"] = np.clip(
        1.10 + 0.10 * h + rng.normal(0, 0.32, n_samples), 0.05, None
    )
    data["croissance_ca"] = 0.02 + 0.05 * h + rng.normal(0, 0.09, n_samples)
    data["log_actif"] = 14.0 + rng.normal(0, 1.6, n_samples)

    # --- étiquette de défaut ------------------------------------------------- #
    logit = (-1.15
             - 0.85 * h
             - 0.70 * bruit
             - 1.20 * np.clip(data["bfr_jours_ca"] - 60.0, 0, None) / 100.0
             + 0.90 * np.clip(1.5 - data["liquidite_generale"], 0, None))
    proba = 1.0 / (1.0 + np.exp(-logit))
    data["defaut"] = (rng.random(n_samples) < proba).astype(int)

    df = pd.DataFrame(data)
    for col in FEATURES:
        df[col] = df[col].astype(float)
    return df[FEATURES + ["defaut"]]


# --------------------------------------------------------------------------- #
# Entraînement
# --------------------------------------------------------------------------- #

@dataclass
class MLResult:
    available: bool
    reason: str = ""
    source: str = "démonstration (données synthétiques)"
    n_samples: int = 0
    n_features: int = 0
    default_rate: float = 0.0
    metrics: dict[str, float] = field(default_factory=dict)
    feature_importance: pd.DataFrame = field(default_factory=pd.DataFrame)
    pipeline: Any = None
    scaler: Any = None
    coefficients: pd.DataFrame = field(default_factory=pd.DataFrame)

    def predict_pd(self, features: pd.DataFrame) -> Optional[float]:
        """Probabilité de défaut d'une entreprise décrite par ses ratios."""
        if not self.available or self.pipeline is None:
            return None
        try:
            proba = float(self.pipeline.predict_proba(features)[0][1])
        except Exception:  # pragma: no cover - robustesse en production
            return None
        if not math.isfinite(proba):
            return None
        return round(proba, 4)

    def contribution_frame(self, features: pd.DataFrame) -> pd.DataFrame:
        """
        Décomposition linéaire de la prédiction (coefficient × écart à la moyenne)
        pour expliquer ce qui pousse la probabilité de défaut à la hausse.
        """
        if not self.available or self.pipeline is None or self.scaler is None:
            return pd.DataFrame()
        try:
            x = self.pipeline.named_steps["imputer"].transform(features)
            x = self.scaler.transform(x)[0]
            coefs = self.pipeline.named_steps["clf"].coef_[0]
        except Exception:  # pragma: no cover
            return pd.DataFrame()

        rows = []
        for name, value, coef in zip(FEATURES, x, coefs):
            rows.append(
                {
                    "Variable": FEATURE_LABELS.get(name, name),
                    "Code": name,
                    "Écart standardisé": round(float(value), 2),
                    "Contribution": round(float(coef * value), 3),
                }
            )
        df = pd.DataFrame(rows)
        return df.sort_values("Contribution", key=lambda s: s.abs(), ascending=False)


def train_model(
    user_df: Optional[pd.DataFrame] = None,
    seed: int = 42,
    n_samples: int = 8000,
) -> MLResult:
    """
    Entraîne le modèle de probabilité de défaut.

    ``user_df`` (optionnel) doit contenir les colonnes :data:`FEATURES` et une
    colonne cible ``defaut`` (1 = défaillance).
    """
    try:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.impute import SimpleImputer
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import roc_auc_score
        from sklearn.model_selection import train_test_split
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler
    except Exception as exc:  # pragma: no cover
        return MLResult(available=False, reason=f"scikit-learn indisponible ({exc})")

    if user_df is not None and len(user_df) >= 120:
        missing = [c for c in FEATURES if c not in user_df.columns]
        if "defaut" not in user_df.columns:
            return MLResult(
                available=False,
                reason="La colonne cible « defaut » est absente du fichier fourni.",
            )
        if missing:
            return MLResult(
                available=False,
                reason="Colonnes manquantes dans le fichier : " + ", ".join(missing),
            )
        df = user_df[FEATURES + ["defaut"]].copy()
        source = "vos données (import)"
    else:
        df = generate_synthetic_dataset(n_samples=n_samples, seed=seed)
        source = "démonstration (données synthétiques)"
        if user_df is not None:
            source += " — fichier ignoré (moins de 120 lignes exploitables)"

    df = df.replace([np.inf, -np.inf], np.nan)
    X = df[FEATURES].astype(float)
    y = df["defaut"].astype(int)
    for col in FEATURES:
        X[col] = X[col].clip(*BOUNDS.get(col, (-1e9, 1e9)))

    if y.nunique() < 2 or len(df) < 60:
        return MLResult(
            available=False,
            reason="Jeu de données insuffisant (il faut les deux classes : saines et défaillantes).",
        )

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=seed, stratify=y
    )

    pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced")),
    ])
    pipeline.fit(X_train, y_train)

    rf = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("clf", RandomForestClassifier(
            n_estimators=250, max_depth=8, min_samples_leaf=10,
            random_state=seed, n_jobs=-1, class_weight="balanced_subsample",
        )),
    ])
    rf.fit(X_train, y_train)

    metrics: dict[str, float] = {}
    try:
        metrics["auc_logistique"] = round(float(roc_auc_score(y_test, pipeline.predict_proba(X_test)[:, 1])), 4)
        metrics["auc_foret_aleatoire"] = round(float(roc_auc_score(y_test, rf.predict_proba(X_test)[:, 1])), 4)
    except Exception:  # pragma: no cover
        pass
    metrics["taux_de_defaillance"] = round(float(y.mean()), 4)
    metrics["n_apprentissage"] = int(len(X_train))
    metrics["n_test"] = int(len(X_test))

    coefs = pd.DataFrame({
        "Variable": [FEATURE_LABELS.get(f, f) for f in FEATURES],
        "Code": FEATURES,
        "Coefficient": np.round(pipeline.named_steps["clf"].coef_[0], 3),
    }).sort_values("Coefficient", ascending=False)

    try:
        importances = rf.named_steps["clf"].feature_importances_
        imp = pd.DataFrame({
            "Variable": [FEATURE_LABELS.get(f, f) for f in FEATURES],
            "Code": FEATURES,
            "Importance": np.round(importances, 4),
        }).sort_values("Importance", ascending=False)
    except Exception:  # pragma: no cover
        imp = pd.DataFrame()

    return MLResult(
        available=True,
        source=source,
        n_samples=int(len(df)),
        n_features=len(FEATURES),
        default_rate=round(float(y.mean()), 4),
        metrics=metrics,
        feature_importance=imp.reset_index(drop=True),
        pipeline=pipeline,
        scaler=pipeline.named_steps["scaler"],
        coefficients=coefs.reset_index(drop=True),
    )


def template_training_dataset(n_rows: int = 200, seed: int = 7) -> pd.DataFrame:
    """Jeu de données d'exemple (mêmes colonnes que celles attendues en import)."""
    df = generate_synthetic_dataset(n_samples=max(n_rows, 120), seed=seed)
    return df.head(n_rows).reset_index(drop=True)
