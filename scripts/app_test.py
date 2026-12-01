"""
RiskPilot - test d'intégration de l'interface Streamlit.

Exécution :  python scripts/app_test.py

Le script exécute réellement `app.py` avec le moteur de test de Streamlit
(`AppTest`), parcourt les huit pages et déclenche les interactions principales.
Il échoue si une exception est levée côté application.
"""

from __future__ import annotations

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from streamlit.testing.v1 import AppTest  # noqa: E402

ECHECS: list[str] = []


def verifier(condition: bool, message: str) -> None:
    print(("  [OK]   " if condition else "  [ECHEC] ") + message)
    if not condition:
        ECHECS.append(message)


def controler(at: AppTest, contexte: str) -> None:
    if at.exception:
        for exc in at.exception:
            print(f"  [EXCEPTION] {contexte} : {exc.value}")
            trace = getattr(exc, "stack_trace", None)
            if isinstance(trace, (list, tuple)):
                trace = "\n".join(str(t) for t in trace)
            if trace:
                print("  " + str(trace).replace("\n", "\n  ")[:3000])
        ECHECS.append(f"{contexte} : exception")
    else:
        verifier(True, f"{contexte} : rendu sans erreur")


print("=== Démarrage de l'application ===")
at = AppTest.from_file(str(RACINE / "app.py"), default_timeout=180)
at.run()
controler(at, "Démarrage (page d'accueil)")
verifier(len(at.sidebar.radio) == 1, "Navigation présente dans la barre latérale")

pages = [r.options for r in at.sidebar.radio][0]
print(f"\n=== Parcours des {len(pages)} pages ===")

for page in pages[1:]:
    at.sidebar.radio[0].set_value(page)
    at.run()
    controler(at, page)

print("\n=== Interactions : saisie et enregistrement ===")
at.sidebar.radio[0].set_value("📝 Saisie des données")
at.run()
verifier(len(at.text_input) + len(at.number_input) > 20,
         f"Formulaire : {len(at.number_input)} champs numériques rendus")
# modifier le chiffre d'affaires (premier champ numérique du formulaire)
avant = at.session_state["donnees"]["chiffre_affaires"]
at.number_input[0].set_value(12_500_000.0)
at.button[0].click()  # bouton de soumission du formulaire
at.run()
controler(at, "Soumission du formulaire")
verifier(at.session_state["donnees"]["chiffre_affaires"] != avant,
         "La modification du formulaire est bien enregistrée")

print("\n=== Interactions : jeu de démonstration ===")
at.sidebar.radio[0].set_value("📝 Saisie des données")
at.run()
boutons = [b for b in at.button if b.label.startswith("📥 Analyser")]
verifier(len(boutons) == 3, f"{len(boutons)} boutons de démonstration trouvés")
noms_charges = []
for indice in range(len(boutons)):
    boutons = [b for b in at.button if b.label.startswith("📥 Analyser")]
    boutons[indice].click()
    at.run()
    noms_charges.append(at.session_state["entreprise"])
    if indice == 0:
        controler(at, "Chargement d'un cas de démonstration")
verifier(len(set(noms_charges)) == 3,
         f"Les trois cas se chargent distinctement : {', '.join(noms_charges)}")
verifier(at.session_state["donnees"]["chiffre_affaires"] > 0,
         "Les données du cas chargé sont renseignées")
verifier(any(at.session_state["donnees"].get(k) is True
             for k in ("sig_incidents_bancaires", "sig_pertes_recurrentes")),
         "Les signaux faibles d'un cas dégradé sont bien chargés")

print("\n=== Interactions : scénarios de projection ===")
at.sidebar.radio[0].set_value("🔮 Prévisions & scénarios")
at.run()
controler(at, "Page prévisions (cas dégradé)")
scenario = at.radio[0]
verifier("Pessimiste" in scenario.options, "Sélecteur de scénario disponible")
scenario.set_value("Pessimiste")
at.run()
controler(at, "Scénario pessimiste")
at.radio[0].set_value("Optimiste")
at.run()
controler(at, "Scénario optimiste")
at.radio[0].set_value("Personnalisé")
at.run()
controler(at, "Scénario personnalisé")

print("\n=== Interactions : portefeuille ===")
at.sidebar.radio[0].set_value("🏢 Portefeuille multi-entreprises")
at.run()
controler(at, "Portefeuille vide")
bouton_demo = [b for b in at.button if "démonstration" in b.label]
verifier(len(bouton_demo) == 1, "Bouton de chargement du portefeuille présent")
bouton_demo[0].click()
at.run()
controler(at, "Portefeuille de démonstration chargé")
verifier(len(at.session_state["portefeuille"]) == 9,
         "9 lignes chargées dans le portefeuille")

print("\n=== Interactions : modèle d'apprentissage ===")
at.sidebar.radio[0].set_value("🧠 Modèle d'apprentissage")
at.run()
controler(at, "Page modèle (après entraînement)")
verifier(any("AUC" in m.label for m in at.metric),
         "Les métriques du modèle sont affichées")

print("\n=== Interactions : plan d'actions ===")
at.sidebar.radio[0].set_value("🛠️ Plan d'actions préventives")
at.run()
controler(at, "Plan d'actions (cas dégradé)")
verifier(len(at.dataframe) >= 1, "Le plan d'actions est affiché")

print("\n=== Interactions : filtre du plan ===")
if at.multiselect:
    at.multiselect[0].set_value(["🟠 Courte échéance"])
    at.run()
    controler(at, "Filtrage par priorité")

print("\n=== Interactions : devise et secteur ===")
at.sidebar.selectbox[0].set_value("BTP / construction")
at.run()
controler(at, "Changement de secteur")
verifier(at.session_state["secteur"] == "BTP / construction",
         "Le secteur est pris en compte")
at.sidebar.selectbox[1].set_value("MAD (DH)")
at.run()
controler(at, "Changement de devise")
verifier(at.session_state["devise"] == "MAD (DH)", "La devise est prise en compte")

print("\n=== RÉSULTAT ===")
if ECHECS:
    print(f"❌ {len(ECHECS)} problème(s) :")
    for e in ECHECS:
        print(f"   - {e}")
    sys.exit(1)
print("✅ Interface validée sur toutes les pages et interactions testées.")
