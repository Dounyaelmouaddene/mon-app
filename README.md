# 🛡️ RiskPilot — Prévision et anticipation des risques financiers

Application **Streamlit** d'analyse prédictive du risque de défaillance des
entreprises : elle transforme des états financiers en **diagnostic graphique**,
**score de risque**, **probabilité de défaut** et **plan d'actions préventives**
chiffré.

---

## 1. Démarrage rapide

### Option A — double-clic (Windows)

Lancez `lancer.bat`. Le script vérifie Python, installe les dépendances
manquantes, démarre le serveur **puis** ouvre le navigateur une fois le serveur
prêt (l'adresse est alors garantie accessible). Laissez la fenêtre noire
ouverte : la fermer arrête l'application.

### Option B — ligne de commande

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

L'application s'ouvre sur <http://localhost:8501> (ou
<http://127.0.0.1:8501>).

> Python 3.10 ou plus récent est nécessaire (testé avec Python 3.12, Streamlit
> 1.66, pandas 3.0, Plotly 7.1, scikit-learn 1.9).

### Vérifier l'installation

```bash
python scripts/selftest.py     # logique métier, calculs, graphiques
python scripts/app_test.py     # parcours complet de l'interface
```

### Le navigateur affiche « Ce site est inaccessible » / ERR_CONNECTION_REFUSED

Cette erreur signifie que **le serveur n'est pas démarré** (ou pas encore) : le
navigateur n'a rien à qui se connecter. Dans l'ordre :

1. **Vérifiez que la fenêtre noire est toujours ouverte.** La fermer (ou la
   croix rouge) arrête le serveur. Relancez `lancer.bat` et attendez le message
   `Uvicorn server started`.
2. **Vérifiez l'adresse.** Utilisez <http://127.0.0.1:8501> plutôt que
   `localhost`, et assurez-vous que le navigateur n'a pas basculé en `https://`
   (une page HTTPS sur ce port échoue systématiquement).
3. **Vérifiez que le port est libre** :
   ```powershell
   Get-NetTCPConnection -State Listen -LocalPort 8501
   ```
   Si un autre programme occupe 8501, lancez sur un autre port :
   ```bash
   python -m streamlit run app.py --server.port=8502
   ```
   puis ouvrez <http://127.0.0.1:8502>.
4. **Test direct du serveur**, indépendant du navigateur :
   ```powershell
   Invoke-WebRequest http://127.0.0.1:8501/_stcore/health -UseBasicParsing
   ```
   La réponse doit être `ok`. Si c'est le cas, le problème vient du navigateur
   (cache, proxy, extension) : essayez une fenêtre de navigation privée.

---

## 2. Ce que fait l'application

| Page | Contenu |
|---|---|
| **Accueil & méthode** | Présentation des trois moteurs de score et des limites. |
| **Saisie des données** | Formulaire guidé (26 postes + 9 signaux faibles), import CSV/Excel, historique des exercices, trois cas de démonstration. |
| **Diagnostic financier** | Soldes de gestion, bilan, 19 ratios notés, positionnement sectoriel, graphiques (structure, BFR, radar). |
| **Score & alertes** | Score 0-100, classe A→E, probabilité de défaut, alertes de franchissement de seuils, Altman Z'/Z''. |
| **Prévisions & scénarios** | Projection à 5 ans (Base / Pessimiste / Optimiste / Personnalisé), trajectoire du score, trésorerie, détection de la première rupture. |
| **Plan d'actions** | Recommandations priorisées, chiffrées en points de score, en trésorerie et en résultat. Export CSV/Excel. |
| **Portefeuille** | Analyse simultanée de plusieurs entreprises, cartographie score × taille, classement, alertes critiques. |
| **Modèle d'apprentissage** | Probabilité de défaut par régression logistique, explicabilité variable par variable, réentraînement sur vos données. |

---

## 3. Les trois moteurs de risque

### 3.1 Score expert (0-100)

Chaque ratio est noté de 0 à 100 selon des **bandes de seuils explicites**
(`src/config.py`, `RATIO_SPECS`), puis agrégé par dimension :

| Dimension | Pondération |
|---|---|
| 💧 Liquidité & trésorerie | 25 % |
| 🏛️ Structure financière | 25 % |
| 📈 Rentabilité | 20 % |
| 🔄 Gestion & rotation | 15 % |
| 🚀 Croissance & dynamisme | 15 % |

Des **malus** sont ensuite appliqués pour les signaux faibles déclarés
(incidents bancaires, retards de salaires, dépendance client, pertes
récurrentes, contentieux, réserves de l'auditeur…). Les ratios non calculables
sont ignorés et les pondérations renormalisées.

### 3.2 Altman Z'-Score

Modèle académique de référence (Altman, 1983, entreprises non cotées) :

```
Z' = 0,717·X1 + 0,847·X2 + 3,107·X3 + 0,420·X4 + 0,998·X5
```

* `X1` = BFR / total actif
* `X2` = réserves / total actif
* `X3` = résultat d'exploitation / total actif
* `X4` = capitaux propres / total dettes
* `X5` = chiffre d'affaires / total actif

Zones : **> 2,90** saine · **1,23 – 2,90** grise · **< 1,23** détresse.
Le Z''-Score (services / marchés émergents) est également calculé.

### 3.3 Modèle d'apprentissage

Régression logistique (19 variables, standardisées) + forêt aléatoire de
contrôle. Par défaut, le modèle est entraîné sur un jeu **synthétique de
démonstration** : il illustre la méthode et **ne doit pas être utilisé en
production**. Importez un historique réel (colonne `defaut` = 1/0) pour le
réentraîner.

### 3.4 Probabilité de défaut combinée

Moyenne pondérée : expert 45 % · Altman 25 % · apprentissage 30 %. Les moteurs
indisponibles voient leur poids redistribué automatiquement.

---

## 4. Structure du projet

```
mon-app/
├── app.py                  # application Streamlit (8 pages)
├── lancer.bat              # lanceur Windows
├── requirements.txt
├── .streamlit/config.toml  # thème
├── src/
│   ├── config.py           # schéma de saisie, seuils, pondérations, repères sectoriels
│   ├── ratios.py           # retraitement comptable, ratios, Altman
│   ├── scoring.py          # notation par bandes, score, PD, alertes
│   ├── forecast.py         # projections et scénarios
│   ├── actions.py          # moteur de recommandations préventives
│   ├── ml_model.py         # modèle de probabilité de défaut
│   ├── charts.py           # figures Plotly
│   └── io_utils.py         # import CSV/Excel, modèle de fichier, contrôles, démo
└── scripts/
    ├── selftest.py         # tests de la logique métier et des graphiques
    └── app_test.py         # test d'intégration de l'interface
```

---

## 4 bis. Déploiement sur Streamlit Community Cloud

Le dépôt est prêt à être déployé : `app.py` est à la racine, les dépendances
sont dans `requirements.txt` et le thème dans `.streamlit/config.toml`.

1. Pousser le dépôt sur GitHub :
   ```bash
   git remote add origin https://github.com/Dounyaelmouaddene/mon-app.git
   git branch -M main
   git push -u origin main
   ```
2. Aller sur <https://share.streamlit.io>, se connecter avec GitHub.
3. **New app** → dépôt `Dounyaelmouaddene/mon-app`, branche `main`,
   *Main file path* = `app.py`.
4. Dans **Advanced settings**, choisir Python 3.12 (version testée).
5. **Deploy** : le premier build installe `requirements.txt` (~2-3 min).

L'application est ensuite accessible à une adresse du type
`https://mon-app-xxxx.streamlit.app` et se redéploie automatiquement à chaque
`git push` sur `main`.

> Aucun secret n'est nécessaire. En cas d'échec de build, consulter les logs
> Streamlit Cloud : la cause est presque toujours une version de dépendance
> ou un fichier manquant à la racine du dépôt.

---

## 5. Format des fichiers importés

Une ligne = **un exercice** pour **une entreprise**. Les colonnes peuvent être
nommées en français (libellés du modèle) ou par leur code technique.

| Colonne | Contenu | Obligatoire |
|---|---|---|
| `Entreprise`, `Secteur d'activité` | identification (multi-sociétés) | recommandé |
| `Exercice (année)` | année de clôture | oui |
| `Chiffre d'affaires net` | ventes nettes | oui |
| `Achats consommés / coût des ventes` | achats | oui |
| `Charges de personnel`, `Autres charges externes` | charges d'exploitation | oui |
| `Dotations aux amortissements et provisions` | charge non décaissée | oui |
| `Charges financières (intérêts)` | intérêts | oui |
| `Immobilisations nettes`, `Stocks`, `Créances clients`, `Trésorerie et équivalents` | actif | oui |
| `Capital social`, `Réserves et report à nouveau` | fonds propres | oui |
| `Dettes financières à moyen et long terme`, `Concours bancaires courants` | dettes | oui |
| `Dettes fournisseurs`, `Dettes fiscales et sociales` | passif circulant | oui |
| `Taux d'impôt sur les sociétés` | en décimal (0,20 = 20 %) | oui |
| `Chiffre d'affaires de l'exercice précédent` | croissance | si pas d'historique |
| `Poids du principal client dans le CA` | concentration | non |
| `sig_*` | signaux faibles (booléens) | non |

Le bouton **« Modèle de fichier (CSV) »** de la page de saisie génère un fichier
prêt à remplir ; **« Exemple complet (CSV) »** fournit trois entreprises
fictives sur trois exercices.

### Règles de cohérence contrôlées

* équilibre actif = passif (écart > 1 % signalé) ;
* valeurs négatives impossibles (stocks, trésorerie, capital…) ;
* chiffre d'affaires nul, EBE négatif, capitaux propres négatifs ;
* taux d'impôt hors bornes.

---

## 6. Adapter l'outil à votre contexte

Tout est centralisé dans `src/config.py` :

* **changer les seuils** : `RATIO_SPECS` (bandes de notation et sens
  d'amélioration) ;
* **changer le poids des dimensions** : `DIMENSIONS` ;
* **changer les malus qualitatifs** : `SIGNAL_WEIGHTS` et `signal_penalties()` ;
* **ajuster les repères sectoriels** : `SECTOR_BENCHMARKS` ;
* **modifier les scénarios** : `DEFAULT_SCENARIOS` ;
* **ajouter un poste comptable** : ajouter un `Field` dans `FIELDS`, puis
  l'intégrer à `compute_aggregates()` (et aux règles de notation si nécessaire).

---

## 7. Limites et avertissement

* Les résultats dépendent **entièrement de la qualité des données** fournies.
* Les seuils, pondérations et repères sectoriels sont des **choix d'analyste** :
  ils doivent être calibrés sur votre secteur et votre historique.
* Les projections sont **déterministes** : elles testent la cohérence d'un jeu
  d'hypothèses, elles ne prédisent pas l'avenir.
* Le modèle de démonstration est entraîné sur des **données synthétiques**.
* Cet outil est une **aide à la décision**. Il ne constitue ni un audit, ni une
  opinion d'expert-comptable, ni un conseil juridique ou financier.
* En cas de difficulté avérée, les dispositifs de prévention amiable (mandat ad
  hoc, conciliation, médiateur du crédit, commission des chefs de services
  financiers) doivent être mobilisés avec vos conseils avant toute cessation des
  paiements.

---

## 8. Pistes d'évolution

* Brancher une base de données (PostgreSQL) et un historique multi-exercices
  complet plutôt qu'un import de fichier.
* Ajouter des modèles de survie (Cox) ou des gradient boosting calibrés, avec
  validation temporelle (*out-of-time*).
* Intégrer des données non financières : retards de paiement inter-entreprises,
  notation Banque de France, données sectorielles INSEE.
* Générer un rapport PDF de synthèse par entreprise.
* Mettre en place un suivi mensuel (alertes par e-mail) sur un portefeuille.
