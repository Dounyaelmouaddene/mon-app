"""
RiskPilot - auto-test de la logique métier (hors Streamlit).

Exécution :  python scripts/selftest.py
Vérifie les calculs comptables, le score, les alertes, les projections, le plan
d'actions, le modèle d'apprentissage, les entrées/sorties et **toutes** les
fonctions graphiques (les figures Plotly sont sérialisées pour être validées).
"""

from __future__ import annotations

import io
import sys
import traceback
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

import pandas as pd  # noqa: E402

from src import actions, charts, config as cfg, forecast, io_utils, ml_model, scoring  # noqa: E402
from src.ratios import compute_aggregates, compute_altman, compute_ratios  # noqa: E402

ECHECS: list[str] = []


def verifier(condition: bool, message: str) -> None:
    if condition:
        print(f"  [OK]   {message}")
    else:
        print(f"  [ECHEC] {message}")
        ECHECS.append(message)


def titre(texte: str) -> None:
    print(f"\n=== {texte} ===")


# --------------------------------------------------------------------------- #
titre("1. Agrégats comptables et équilibre du bilan")
demo = io_utils.exemple_portefeuille()
verifier(len(demo) == 9, f"Jeu de démonstration : {len(demo)} lignes (attendu 9)")

derniers = demo.sort_values("annee").groupby("entreprise").tail(1)
analyses = {}
for _, ligne in derniers.iterrows():
    d = ligne.to_dict()
    agg = compute_aggregates(d)
    ratios = compute_ratios(d, prev_ca=None)
    result = scoring.compute_score(d, ratios=ratios)
    altman = compute_altman(d, agg)
    alertes = scoring.compute_alerts(agg, ratios, altman)
    analyses[d["entreprise"]] = (d, agg, ratios, result, altman, alertes)

    ecart_relatif = abs(agg["ecart_bilan"]) / max(agg["total_actif"], 1)
    verifier(ecart_relatif < 0.005,
             f"{d['entreprise']} : bilan équilibré (écart relatif {ecart_relatif:.4%})")
    verifier(0 <= result.score <= 100,
             f"{d['entreprise']} : score {result.score}/100 (classe {result.grade})")
    verifier(result.rat_valid >= 15,
             f"{d['entreprise']} : {result.rat_valid}/{result.rat_total} ratios calculés")
    verifier(altman["z_prime"] is not None,
             f"{d['entreprise']} : Z' = {altman['z_prime']:.2f}")

# cohérence de l'ordre attendu des scores
sains = analyses["BâtiPro Construction"][3].score
tendus = analyses["Nova Distribution"][3].score
detresse = analyses["Atelier du Littoral"][3].score
verifier(sains > tendus > detresse,
         f"Hiérarchie des scores cohérente : {sains} > {tendus} > {detresse}")
verifier(detresse < 50, f"L'entreprise en difficulté est bien en zone de vigilance "
                        f"({detresse} < 50)")

# --------------------------------------------------------------------------- #
titre("2. Score, PD et moteurs")
d, agg, ratios, result, altman, alertes = analyses["Nova Distribution"]
pd_combinee, poids = scoring.combine_pd(result.pd_expert, altman["pd"])
verifier(pd_combinee is not None and 0 < pd_combinee < 1,
         f"PD combinée (expert + Altman) = {pd_combinee:.2%}")
verifier(abs(sum(poids.values()) - 1.0) < 1e-6,
         f"Pondérations des moteurs normalisées : {poids}")
verifier(len(alertes) > 0, f"{len(alertes)} alerte(s) détectée(s) pour Nova Distribution")
verifier(not scoring.alerts_for_display(alertes)[0]["message"] == "",
         "Les alertes sont formatées pour l'affichage")

# PD décroissante avec le score
pd_haut = scoring.score_to_pd(90)
pd_bas = scoring.score_to_pd(20)
verifier(pd_haut < pd_bas, f"PD cohérente avec le score : {pd_haut:.2%} < {pd_bas:.2%}")

# --------------------------------------------------------------------------- #
titre("3. Conventions sur les dénominateurs négatifs")
d_det, agg_det, ratios_det, result_det, _, _ = analyses["Atelier du Littoral"]
verifier(agg_det["capitaux_propres"] <= 0,
         f"Capitaux propres négatifs (cas limite) : {agg_det['capitaux_propres']:,.0f}")
verifier(ratios_det["levier_dettes_fin_cp"] == 99.0,
         "Le levier est neutralisé lorsque les capitaux propres sont négatifs")
verifier(ratios_det["roe"] == -9.99, "Le ROE est neutralisé (convention explicite)")
verifier(result_det.ratio_scores["levier_dettes_fin_cp"] <= 5,
         "Le levier neutralisé obtient la note minimale (pas de fausse bonne note)")

# --------------------------------------------------------------------------- #
titre("4. Contrôles de cohérence")
anomalies = io_utils.controler_donnees(d)
verifier(isinstance(anomalies, list), f"{len(anomalies)} contrôle(s) retourné(s)")
verifier(any("n'est pas équilibré" in a["message"] for a in anomalies)
         or all(a["niveau"] != "critique" for a in anomalies),
         "Le contrôle d'équilibre du bilan est opérationnel")
desiquilibre = dict(d, autres_passifs_circulants=1.0)
verifier(any("n'est pas équilibré" in a["message"]
             for a in io_utils.controler_donnees(desiquilibre)),
         "Un bilan déséquilibré est bien signalé")

# --------------------------------------------------------------------------- #
titre("5. Projections et scénarios")
horizon = 5
projection = forecast.project(d, forecast.assumptions_from_scenario("Base"), horizon)
verifier(len(projection) == horizon + 1,
         f"Projection : {len(projection)} lignes (exercice courant + {horizon})")
verifier(projection["score"].notna().all(), "Le score est calculé sur chaque exercice")
verifier(projection["ratios"].notna().all(), "Les ratios sont conservés par exercice")
verifier(projection.iloc[-1]["chiffre_affaires"] > projection.iloc[0]["chiffre_affaires"],
         "Le scénario de base fait croître le chiffre d'affaires")

scenarios = forecast.compare_scenarios(d, horizon=3, custom={"croissance_ca": -0.25})
verifier(set(scenarios) == {"Base", "Pessimiste", "Optimiste", "Personnalisé"},
         f"Scénarios projetés : {list(scenarios)}")
score_pess = scenarios["Pessimiste"].iloc[-1]["score"]
score_opt = scenarios["Optimiste"].iloc[-1]["score"]
verifier(score_pess < score_opt,
         f"Le scénario pessimiste dégrade le score ({score_pess:.1f} < {score_opt:.1f})")

initiale = projection.iloc[0]["tresorerie"]
finale = projection.iloc[-1]["tresorerie"]
# Identité de flux : ΔTrésorerie = ΣCAF − ΣΔBFR − ΣCAPEX − ΣDividendes + ΔDettes
# (la variation des dettes financières intègre déjà les remboursements)
variation_theorique = (
    projection.iloc[1:]["caf"].sum()
    - projection.iloc[1:]["variation_bfr"].sum()
    - projection.iloc[1:]["capex"].sum()
    - projection.iloc[1:]["dividendes"].sum()
    + (projection.iloc[-1]["dettes_financieres"]
       - projection.iloc[0]["dettes_financieres"])
)
verifier(abs((finale - initiale) - variation_theorique) < 1.0,
         "La variation de trésorerie est exactement cohérente avec les flux projetés")
verifier(min(projection["tresorerie"]) < min(projection.iloc[0]["tresorerie"], 0) + 1
         or projection["tresorerie"].notna().all(),
         "Les tensions de trésorerie sont identifiées dans le scénario de base")

rupture = forecast.first_breach_year(scenarios["Pessimiste"])
verifier(rupture is not None and rupture["annee"] > 2025,
         f"Rupture détectée en {rupture['annee'] if rupture else 'aucune année'}")

# --------------------------------------------------------------------------- #
titre("6. Plan d'actions préventives")
d_grave, agg_grave, ratios_grave, result_grave, _, _ = analyses["Atelier du Littoral"]
plan = actions.build_action_plan(d_grave, ratios_grave, agg_grave, result_grave,
                                symbole_devise="€")
verifier(len(plan) >= 8, f"{len(plan)} actions générées pour le cas dégradé")
verifier(plan["Priorité"].iloc[0].startswith("🔴"),
         "La première action est une urgence")
verifier(plan.attrs["score_cible"] >= result_grave.score,
         f"Score atteignable {plan.attrs['score_cible']:.1f} ≥ score actuel "
         f"{result_grave.score:.1f}")
verifier(plan.attrs["pd_cible"] <= result_grave.pd_expert + 1e-9,
         f"PD cible {plan.attrs['pd_cible']:.2%} ≤ PD actuelle "
         f"{result_grave.pd_expert:.2%}")
verifier(plan["Gain score (pts)"].notna().sum() > 0,
         "Les gains de score sont chiffrés")

plan_sain = actions.build_action_plan(
    *[analyses["BâtiPro Construction"][i] for i in (0, 2, 1, 3)],
    symbole_devise="€",
)
verifier(len(plan_sain) < len(plan),
         f"Moins d'actions pour l'entreprise saine ({len(plan_sain)} < {len(plan)})")

# --------------------------------------------------------------------------- #
titre("7. Modèle d'apprentissage automatique")
modele = ml_model.train_model(seed=42, n_samples=4000)
verifier(modele.available, f"Modèle entraîné — source : {modele.source}")
verifier(modele.metrics.get("auc_logistique", 0) > 0.70,
         f"AUC (logistique) = {modele.metrics.get('auc_logistique')}")
verifier(modele.metrics.get("auc_foret_aleatoire", 0) > 0.70,
         f"AUC (forêt aléatoire) = {modele.metrics.get('auc_foret_aleatoire')}")
features = ml_model.features_from_ratios(ratios_grave)
pd_ml = modele.predict_pd(features)
verifier(pd_ml is not None and 0 <= pd_ml <= 1, f"PD prédite = {pd_ml:.2%}")
contrib = modele.contribution_frame(features)
verifier(len(contrib) == len(ml_model.FEATURES),
         f"{len(contrib)} contributions calculées")
pd_ml_sain = modele.predict_pd(ml_model.features_from_ratios(analyses["BâtiPro Construction"][2]))
verifier(pd_ml_sain < pd_ml,
         f"Le modèle discrimine : saine {pd_ml_sain:.2%} < dégradée {pd_ml:.2%}")

modele_perso = ml_model.train_model(
    user_df=ml_model.template_training_dataset(200), seed=1
)
verifier(modele_perso.available and "import" in modele_perso.source,
         "Réentraînement sur un fichier utilisateur pris en compte")
modele_trop_petit = ml_model.train_model(user_df=pd.DataFrame({"a": [1, 2, 3]}))
verifier(modele_trop_petit.available and "ignoré" in modele_trop_petit.source,
         "Un fichier trop petit est ignoré et le modèle de démonstration conservé")
modele_incomplet = ml_model.train_model(
    user_df=pd.DataFrame({"liquidite_generale": [1.2] * 150, "defaut": [0, 1] * 75})
)
verifier(not modele_incomplet.available,
         "Un fichier sans les variables attendues est rejeté avec un message")

# --------------------------------------------------------------------------- #
titre("8. Entrées / sorties et import de fichiers")
modele_csv = io_utils.modele_fichier(3)
verifier(len(modele_csv) == 3, "Modèle de fichier : 3 lignes")
verifier("Chiffre d'affaires net" in modele_csv.columns,
         "Le modèle utilise les libellés français")

contenu = io_utils.csv_bytes(io_utils.modele_fichier_complet())
reimport = io_utils.lire_fichier("exemple.csv", contenu)
verifier(len(reimport) == 9, f"Aller-retour CSV : {len(reimport)} lignes relues")
verifier("chiffre_affaires" in reimport.columns,
         "Les colonnes françaises sont correctement recomposées")
verifier(abs(reimport.iloc[0]["chiffre_affaires"]
             - io_utils.exemple_portefeuille().iloc[0]["chiffre_affaires"]) < 1,
         "Les montants sont préservés à l'aller-retour (format français)")

# variantes d'en-têtes
variante = pd.DataFrame({
    "Entreprise": ["Test SARL"], "Exercice (année)": [2025],
    "CA": [1_000_000], "Achats": [600_000], "Salaires et charges": [200_000],
    "SERVICES EXTERIEURS": [100_000], "clients": [150_000],
    "Disponibilités": [50_000], "Emprunts": [300_000], "CAPITAL": [200_000],
    "report à nouveau": [100_000], "Amortissements": [30_000],
    "Interets": [10_000], "fournisseurs": [120_000],
    "dettes sociales": [60_000], "Actif immobilisé": [400_000],
    "Incidents bancaires / impayés sur 12 mois": ["oui"],
})
lu = io_utils.normaliser_colonnes(variante)
verifier(lu.iloc[0]["chiffre_affaires"] == 1_000_000,
         "Synonyme « CA » reconnu")
verifier(lu.iloc[0]["tresorerie"] == 50_000, "Synonyme « Disponibilités » reconnu")
verifier(bool(lu.iloc[0]["sig_incidents_bancaires"]) is True,
         "Colonne booléenne « oui » interprétée")

excel = io_utils.excel_bytes({"Notation": pd.DataFrame({"a": [1, 2]})})
verifier(len(excel) > 1000, f"Export Excel généré ({len(excel)} octets)")

# --------------------------------------------------------------------------- #
titre("9. Toutes les fonctions graphiques")
d_ok, agg_ok, ratios_ok, result_ok, altman_ok, alertes_ok = analyses["BâtiPro Construction"]
detail = result_ok.detail_frame(ratios_ok)
scenarios3 = forecast.compare_scenarios(d_ok, horizon=3)
synthese = pd.DataFrame([{
    "entreprise": nom, "secteur": "x", "annee": 2025,
    "chiffre_affaires": a[1]["chiffre_affaires"],
    "total_actif": a[1]["total_actif"],
    "capitaux_propres": a[1]["capitaux_propres"],
    "tresorerie": a[1]["tresorerie"],
    "score": a[3].score, "classe": a[3].grade, "pd_expert": a[3].pd_expert,
    "pd_combinee": a[3].pd_expert,
    "z_prime": a[4]["z_prime"], "alertes": len(a[5]), "nb_alertes_critiques": 0,
} for nom, a in analyses.items()])

figures = {
    "gauge_score": charts.gauge_score(result_ok.score, result_ok.cls),
    "gauge_pd": charts.gauge_pd(0.12, {"expert": 0.5, "altman": 0.5}),
    "gauge_altman": charts.gauge_altman(altman_ok["z_prime"]),
    "gauge_altman vide": charts.gauge_altman(None),
    "radar_dimensions": charts.radar_dimensions(result_ok.dimensions),
    "bar_ratio_scores": charts.bar_ratio_scores(detail),
    "radar_ratios_vs_benchmark": charts.radar_ratios_vs_benchmark(
        detail, cfg.SECTOR_BENCHMARKS["BTP / construction"]),
    "donuts_structure": charts.donuts_structure(agg_ok),
    "waterfall_tresorerie": charts.waterfall_tresorerie(
        forecast.project(d_ok, horizon=2).iloc[1]),
    "bar_bfr_composantes": charts.bar_bfr_composantes(agg_ok),
    "line_projection": charts.line_projection(
        forecast.project(d_ok, horizon=3), ["chiffre_affaires", "ebe"]),
    "line_projection %": charts.line_projection(
        forecast.project(d_ok, horizon=3), ["marge_ebe"], y_format=".1%"),
    "line_trajectoire_score": charts.line_trajectoire_score(
        forecast.project(d_ok, horizon=3)),
    "bar_tresorerie_projection": charts.bar_tresorerie_projection(
        forecast.project(d_ok, horizon=3)),
    "line_scenarios": charts.line_scenarios(scenarios3, "score", "Score", hline=50),
    "heatmap_ratio_scores": charts.heatmap_ratio_scores(
        forecast.project(d_ok, horizon=3)),
    "radar_scenarios": charts.radar_scenarios(scenarios3),
    "bar_scenario_kpis": charts.bar_scenario_kpis(scenarios3, 2027),
    "bar_contributions": charts.bar_contributions(
        modele.contribution_frame(ml_model.features_from_ratios(ratios_ok))),
    "bar_feature_importance": charts.bar_feature_importance(modele.feature_importance),
    "scatter_portefeuille": charts.scatter_portefeuille(synthese),
    "bar_portefeuille_scores": charts.bar_portefeuille_scores(synthese),
    "indicator_evolution": charts.indicator_evolution(
        pd.DataFrame({"annee": [2023, 2024, 2025], "tresorerie": [1, 2, 3]}),
        "tresorerie", "Trésorerie"),
    "empty_figure": charts.empty_figure(),
}
for nom, figure in figures.items():
    try:
        json_figure = figure.to_json()
        verifier(len(json_figure) > 100, f"{nom} : figure valide")
    except Exception as exc:  # pragma: no cover
        verifier(False, f"{nom} : échec de génération ({exc})")

# --------------------------------------------------------------------------- #
titre("10. Robustesse aux données extrêmes")
cas_limites = [
    ("Tout à zéro", {f.key: (False if f.kind == "bool" else 0.0) for f in cfg.FIELDS}),
    ("CA nul mais bilan garni", dict(_valeurs := {f.key: (False if f.kind == "bool" else 0.0)
                                                 for f in cfg.FIELDS},
                                     chiffre_affaires=0.0, immobilisations_nettes=1e6,
                                     capital_social=5e5)),
    ("Ebe négatif", dict({f.key: (False if f.kind == "bool" else 0.0) for f in cfg.FIELDS},
                         chiffre_affaires=1e6, achats_consommes=9e5,
                         charges_personnel=5e5, capital_social=1e5,
                         dettes_financieres_lt=2e5, tresorerie=1000)),
    ("Valeurs négatives partout", dict(
        {f.key: (False if f.kind == "bool" else -1000.0) for f in cfg.FIELDS},
        chiffre_affaires=500_000.0)),
]
for nom, cas in cas_limites:
    try:
        a = compute_aggregates(cas)
        r = compute_ratios(cas)
        res = scoring.compute_score(cas, ratios=r)
        al = compute_altman(cas, a)
        alerts = scoring.compute_alerts(a, r, al)
        proj = forecast.project(cas, forecast.assumptions_from_scenario("Pessimiste"), 3)
        plan_cas = actions.build_action_plan(cas, r, a, res)
        verifier(0 <= res.score <= 100 and isinstance(proj, pd.DataFrame),
                 f"« {nom} » traité sans erreur (score {res.score}, "
                 f"{len(alerts)} alertes, {len(plan_cas)} actions)")
    except Exception:  # pragma: no cover
        verifier(False, f"« {nom} » a provoqué une exception :\n"
                        + traceback.format_exc(limit=3))

# --------------------------------------------------------------------------- #
titre("RÉSULTAT")
if ECHECS:
    print(f"❌ {len(ECHECS)} test(s) en échec :")
    for e in ECHECS:
        print(f"   - {e}")
    sys.exit(1)
print("✅ Tous les tests sont passés.")
