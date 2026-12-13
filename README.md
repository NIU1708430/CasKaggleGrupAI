# Quants crims hi haurà la setmana que ve? Predicció setmanal del crim a les 77 àrees de Chicago

**Cas Kaggle · Aprenentatge Computacional (APC) · Grau en Enginyeria Informàtica, UAB · curs 2025-2026**

Autors: **Joel Rillo Fernández - 1708430** · **Elías Pascual Paz - 1672946**

---

## La pregunta

> **Quants crims es registraran la setmana que ve a cadascuna de les 77 *community areas* de Chicago?**

* **Tasca:** regressió de comptes. Una fila és un parell (àrea, setmana de dilluns a diumenge).
* **Atribut a predir:** `n_total`, el nombre de crims registrats a l'àrea aquella setmana.
* **Moment de la predicció:** diumenge al vespre. Només es pot fer servir el que se sabia fins a la setmana anterior.
* **Per què aquesta pregunta i no `arrest`:** en lloc de predir si un crim acaba amb detenció, prediem **on i quants** crims hi haurà. Això respon també quines zones tenen més problemes i de quin tipus, i serveix per planificar recursos.

## Les dades

* **Dataset:** [Chicago Crime — Kaggle](https://www.kaggle.com/datasets/chicago/chicago-crime) (BigQuery: `bigquery-public-data.chicago_crime.crime`). És la rèplica del conjunt oficial [*Crimes - 2001 to Present*](https://data.cityofchicago.org/Public-Safety/Crimes-2001-to-Present/ijzp-q8t2) del portal de dades de Chicago, generat pel sistema CLEAR de la policia. Cada fila és un incident registrat (~8,7 milions des del 2001).
* **Període:** 2015-2025, uns 2,76 milions d'incidents. **El 2025 és el conjunt de test.**
* **Com s'obtenen:** BigQuery demana un compte, així que `src/descarregar_dades.py` consulta directament l'API pública del portal. L'agregació (comptes per dia, àrea i tipus) es fa al servidor amb SoQL. El resultat és a `data/raw/dades_chicago_raw.zip` (9 MB, dins del repositori). L'script el descomprimeix o, amb `--forca`, ho torna a descarregar tot.
* **Límits de les 77 àrees** (per als mapes): conjunt *Boundaries - Community Areas* del mateix portal.

## Resultats principals

| Mètode | MAE validació (2020-24) | **MAE test 2025** [IC 95 %] | WAPE test | R² test |
|---|---|---|---|---|
| **Random Forest** (model final) | **7,82** | **7,42** [7,12 - 7,72] | **12,5 %** | 0,955 |
| HistGradientBoosting (Poisson) | 7,91 | — | — | — |
| B3 · suavitzat exponencial (millor baseline) | 7,96 | 7,68 [7,35 - 8,02] | 12,9 % | 0,951 |
| Ridge | 8,03 | — | — | — |
| B2 · mitjana de 4 setmanes | 8,18 | 7,87 | 13,3 % | 0,950 |
| KNN | 8,38 | — | — | — |
| B1 · setmana passada | 9,78 | 9,59 | 16,2 % | 0,926 |

*Al test només s'avalua el model final (i les baselines, que no s'entrenen).*

* **Model final:** Random Forest (`max_features = 0,2`, `min_samples_leaf = 20`, 150 arbres). El vam triar **abans de mirar el test** perquè tenia el MAE mitjà de validació creuada més baix i perquè guanya la millor baseline en **els 5 plecs** de validació.
* **Al test** s'equivoca de mitjana en **7,4 crims per àrea i setmana** i millora el suavitzat exponencial un **3,4 %**. L'interval de confiança aparellat de la diferència, [0,14 - 0,39] crims, no inclou el zero.
* **La predictibilitat és limitada:** gran part de l'error és soroll irreductible, i la corba d'aprenentatge indica que falta senyal, no dades. El model aporta sobretot quan canvia la temporada, als festius i per **detectar setmanes anòmales** (AUC 0,78 contra 0,765 de la baseline). Per triar les 10 àrees amb més crims, no cal cap model: totes dues opcions encerten el 89 %.
* **Zones amb més problemes:** Austin (~14.200 crims/any), Near North Side, Near West Side, Loop i South Shore. Hi ha dos perfils: el **centre**, dominat pels furts, i el **West Side i el South Side**, amb un 36-39 % de crims violents.

![Comparativa de models](figures/02_comparativa_models.png)
![Resultat al test](figures/03_resultat_test.png)
![Mapes per àrea](figures/01_mapes_arees.png)

## Estructura del repositori

```
├── README.md
├── requirements.txt
├── data/
│   ├── raw/dades_chicago_raw.zip      dades crues agregades (es descomprimeix automàticament)
│   └── processed/                     taula setmanal àrea × setmana i info de les àrees
├── notebooks/
│   ├── 01_exploracio.ipynb            apartat 1: dades, atributs, valors perduts, correlacions
│   ├── 02_metode_models.ipynb         apartat 2: partició, mètrica, baselines, 4 models, CV
│   └── 03_resultats.ipynb             apartat 3: test, gràfiques, anàlisi per grups i d'errors
├── src/
│   ├── descarregar_dades.py           consultes SoQL a l'API de Chicago (o descompressió del zip)
│   ├── preparar_dades.py              taula setmanal completa (amb zeros) i famílies de delicte
│   ├── features.py                    variables, totes calculades només amb el passat
│   └── mapes.py                       mapes coroplètics amb matplotlib
├── figures/                           totes les figures, generades pels notebooks
└── resultats/                         resultats de la CV, decisió del model, prediccions del test
```

## Com executar-ho

```bash
git clone <url-del-repositori>
cd <repositori>
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
jupyter notebook
```

Executeu els notebooks **en ordre**: `01_exploracio` → `02_metode_models` → `03_resultats`. El primer descomprimeix les dades i genera la taula setmanal si no existeix. El 02 triga uns 8-10 minuts (la cerca d'hiperparàmetres del Random Forest) i desa el model a `resultats/model_final.joblib`, que el 03 carrega. Hi ha una llavor fixada (`SEED = 42`) a tots els passos aleatoris.

Per tornar a descarregar les dades de l'API (uns minuts): `python src/descarregar_dades.py --forca`, i després `python src/preparar_dades.py`.

## Decisions clau i prevenció del *data leakage*

| Risc | Com s'evita |
|---|---|
| Fer servir el futur per predir el passat | Partició **temporal**: entrenament 2016-2024, test 2025. Validació creuada amb **origen mòbil** (5 plecs anuals, 2020-2024). |
| Repartir una setmana entre entrenament i validació | Els plecs es tallen **per setmanes**: les 77 àrees d'una setmana van sempre juntes. |
| Variables que veuen la setmana que es prediu | Tots els retards i mitjanes fan `shift(1)` abans de calcular res (`src/features.py`). |
| Atributs posteriors al crim | `arrest`, `description`, etc. **no entren** al model: no existeixen abans del crim. |
| Escalat o codificació ajustats amb validació o test | `StandardScaler` i `OneHotEncoder` dins d'un `Pipeline`, ajustats a cada plec. |
| Triar res mirant el test | Model, hiperparàmetres, mètrica i llindars es fixen al notebook 02. El test s'avalua **una sola vegada** al 03. |
| Valors perduts mal interpretats | Una àrea-setmana sense crims és un **0 real**: es completa la graella. Els crims sense àrea vàlida (<0,1 %) s'eliminen. |

## Limitacions

Les dades són crims **registrats**, que depenen en part de l'activitat policial (bucle de retroalimentació si el model decidís on patrullar). No tenim població per àrea, de manera que no hi ha taxes per habitant. Les dades públiques arriben amb ~7 dies de retard. El model s'adapta tard als canvis de tendència. Detalls i millores proposades: secció 7 de `notebooks/03_resultats.ipynb`.

## Declaració d'ús d'IA

Hem fet servir **Claude (Anthropic)** com a assistent en aquest projecte, per a:
* plantejar l'estructura del repositori i el protocol de validació a partir de l'enunciat i del material de l'assignatura;
* escriure el codi de descàrrega i preparació de dades, revisar i millorar els notebooks i les funcions de `src/`;
* millorar la redacció dels textos d'interpretació, a partir dels resultats obtinguts en executar el codi.

L'equip ha revisat, executat i entès tot el codi i totes les decisions, i n'és el responsable. 
