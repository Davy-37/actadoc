# Métriques mesurées

Valeurs mesurées, avec leur date et leur protocole. Une case vide correspond à une métrique pas encore mesurée.

| Bloc | Métrique | Valeur | Date | Protocole |
|---|---|---|---|---|
| OCR | CER sans prétraitement (Tesseract, tous types) | 0,31 % `clean` · 0,29 % `light` · 3,26 % `medium` · 11,31 % `heavy` | 2026-12-04 | [OCR](#ocr-sans-prétraitement), corpus 2.0, 2 400 pages |
| OCR | CER avec prétraitement `median` (tous types, ADR 0009) | 0,28 % `clean` · 0,29 % `light` · 3,21 % `medium` · 10,39 % `heavy` | 2026-12-13 | [OCR avec prétraitement](#ocr-avec-prétraitement), corpus 2.0, corpus de test |
| OCR | Gain relatif du prétraitement | CER −6,6 % sur toutes les pages (−8 % `heavy`, −1 % `medium`) ; temps inchangé (choix de l'ADR 0006 sur le corpus 2.0 : CER +0,7 %, temps −40 %) | 2026-12-13 | [OCR avec prétraitement](#ocr-avec-prétraitement), corpus 2.0, corpus de test |
| Corpus | Difficulté : exactitude TF-IDF sur 20 mots consécutifs | 86,6 % (corpus 2.0 ; 92,2 % en 1.0) ; 100 % sur document entier | 2026-12-04 | [Difficulté du corpus](#difficulté-du-corpus) |
| Classification | Exactitude (F1 macro), référence TF-IDF | 100 % `full` · 92,2 % (92,2 %, IC 95 % 91,2–93,1 %) `excerpt-5` · 100 % `excerpt-20` · 100 % `ocr-medium` · 100 % `ocr-heavy` | 2026-12-14 | [Classification](#classification--référence-tf-idf), ADR 0008, corpus 2.0, corpus de test |
| Classification | Exactitude, CamemBERT affiné | | | |
| Classification | F1 macro du modèle retenu | | | |
| Confiance | ECE avant recalage | | | |
| Confiance | ECE après recalage | | | |
| Confiance | Taux d'erreur à 90 % de couverture | | | |
| Extraction | F1 moyen sur 6 types d'entités | | | |
| Extraction | Écart synthétique / réel | | | |
| RAG | Recall@5 sans reranking | | | |
| RAG | Recall@5 avec reranking | | | |
| RAG | Latence de recherche p95 | | | |
| LLM | Conformité au schéma structuré | | | |
| LLM | Abstention correcte hors corpus | | | |
| LLM | Coût par document, API propriétaire | | | |
| LLM | Coût par document, auto-hébergé | | | |
| Anomalies | Précision / rappel sur docs altérés | | | |
| Système | Latence bout-en-bout par document | | | |

## Corpus synthétique

Composition du corpus sur lequel les blocs suivants sont évalués. Les tableaux sont produits par `scripts/corpus_stats.py` ; relancer la commande après toute modification d'un générateur.

Measured on 2026-12-04: corpus version 2.0 (text variation of the 3 document types, #44, #45, #46), 200 documents per type, corpus seed 42, Faker 40.63.0. Command: `python scripts/corpus_stats.py --n 200 --seed 42`.

| Type | Documents | Words (min / mean / max) | PDF pages (min / mean / max) | Entities |
|---|---|---|---|---|
| `lease` | 200 | 149 / 202.1 / 270 | 1 / 1.0 / 1 | 1800 |
| `sale_agreement` | 200 | 155 / 201.0 / 248 | 1 / 1.0 / 1 | 1800 |
| `energy_certificate` | 200 | 83 / 117.7 / 154 | 1 / 1.0 / 1 | 1400 |

| Entity type | `lease` | `sale_agreement` | `energy_certificate` | Total |
|---|---|---|---|---|
| `party` | 400 | 400 | 400 | 1200 |
| `amount` | 600 | 400 | 400 | 1400 |
| `date` | 400 | 400 | 400 | 1200 |
| `cadastral_reference` | 0 | 200 | 0 | 200 |
| `surface` | 200 | 200 | 200 | 600 |
| `termination_clause` | 200 | 200 | 0 | 400 |

| DPE class | A | B | C | D | E | F | G |
|---|---|---|---|---|---|---|---|
| Certificates | 3 | 8 | 33 | 27 | 33 | 49 | 47 |
| Share | 2% | 4% | 16% | 14% | 16% | 24% | 24% |

Share of scanned pages that get each operation (`clean`: none):

| Operation | `light` | `medium` | `heavy` |
|---|---|---|---|
| `rotate` | 100% | 100% | 100% |
| `fold` | 0% | 52% | 100% |
| `stamp` | 0% | 51% | 100% |
| `lighting` | 100% | 100% | 100% |
| `blur` | 0% | 48% | 100% |
| `noise` | 100% | 100% | 100% |
| `jpeg` | 100% | 100% | 100% |

Lecture :

- **Une page par document** : aucun document ne dépasse une page A4. Les actes réels en font souvent plusieurs ; voir [LIMITATIONS.md](LIMITATIONS.md).
- **Types d'entités déséquilibrés** : les références cadastrales n'existent que dans les compromis de vente (200 occurrences, contre 1 400 montants). Le F1 d'extraction sera donc publié par type d'entité, pas seulement en moyenne.
- **Classes DPE** : 48 % de F et G, contre environ 17 % dans le parc français ; distribution non réaliste, connue (voir LIMITATIONS.md).
- **Dégradations** : rotation, éclairage, bruit et JPEG touchent toutes les pages dès le niveau `light` (avec des amplitudes croissantes) ; pli, tampon et flou distinguent `medium` (environ une page sur deux) de `heavy` (toutes les pages).

## Difficulté du corpus

Le corpus doit empêcher un classifieur de reconnaître le type d'un document à quelques phrases fixes. Indicateurs produits par `scripts/corpus_difficulty.py` : vocabulaire partagé entre types, et exactitude d'une régression logistique sur TF-IDF entraînée sur des documents entiers (graine 1) et testée sur d'autres documents (graine 42), entiers puis réduits à des extraits de mots consécutifs. Trois types : le hasard donne 33 %.

### Corpus 2.0 (actuel)

Measured on 2026-12-04: corpus version 2.0, 200 documents per type, training seed 1, test seed 42; 600 training and 600 held-out documents; TF-IDF and logistic regression, scikit-learn 1.9.1; 5 excerpts per held-out document, excerpt seed 0. Command: `python scripts/corpus_difficulty.py --n 200 --train-seed 1 --test-seed 42 --lengths 5 20 50 --excerpts 5`.

| Type | Distinct words | Also used by another type | Only in this type |
|---|---|---|---|
| `lease` | 759 | 630 (83%) | 129 |
| `sale_agreement` | 880 | 641 (73%) | 239 |
| `energy_certificate` | 749 | 633 (85%) | 116 |

| Test input | Accuracy |
|---|---|
| Full document | 100.0% |
| 5 consecutive words | 59.1% |
| 20 consecutive words | 86.6% |
| 50 consecutive words | 99.6% |

### Corpus 1.0 (modèle unique par type, avant #43)

Measured on 2026-12-04: corpus version 1.0, same seeds and settings. Documents written by the generators of commit `5b7eddf` (`git worktree add <dir> 5b7eddf`, then `PYTHONPATH=src python scripts/generate_corpus.py --type <type> --n 200 --seed <1 or 42> --out <corpus>/seed<seed>/<type>` in that folder), then read with `python scripts/corpus_difficulty.py --train-dir <corpus>/seed1 --test-dir <corpus>/seed42 --lengths 5 20 50 --excerpts 5`.

| Type | Distinct words | Also used by another type | Only in this type |
|---|---|---|---|
| `lease` | 687 | 587 (85%) | 100 |
| `sale_agreement` | 799 | 587 (73%) | 212 |
| `energy_certificate` | 670 | 595 (89%) | 75 |

| Test input | Accuracy |
|---|---|
| Full document | 100.0% |
| 5 consecutive words | 66.0% |
| 20 consecutive words | 92.2% |
| 50 consecutive words | 100.0% |

Lecture :

- **Sur un document entier, le type se reconnaît toujours (100 % en 1.0 comme en 2.0).** Les trois types ne parlent pas des mêmes choses (loyer et bailleur, prix et condition suspensive, consommation d'énergie), ce qui vaut aussi pour les documents réels. La variation du texte ne pouvait pas rendre cette tâche difficile ; elle retire les phrases fixes sur lesquelles un modèle pouvait s'appuyer.
- **Sur des extraits courts, la tâche devient plus difficile en 2.0** : 59,1 % au lieu de 66,0 % sur 5 mots, 86,6 % au lieu de 92,2 % sur 20 mots.
- **Le vocabulaire s'agrandit** (de 670–799 à 749–880 mots distincts par type) et la part partagée avec les autres types reste du même ordre (73 à 85 %).
- **Conséquence pour la classification (#4)** : l'exactitude sur des documents synthétiques entiers ne départagera pas TF-IDF et CamemBERT. La comparaison portera sur des extraits, sur le texte OCR des scans dégradés et sur le corpus réel (#6).

## OCR sans prétraitement

Mesure de référence de l'OCR, sur le corpus synthétique scanné aux 4 niveaux. Réglages par défaut de Tesseract (non ajustés), sans prétraitement d'image : c'est la base de comparaison du prétraitement (#37). Définition des taux : [ADR 0004](docs/adr/0004-text-error-rates.md) (erreurs additionnées sur toutes les pages, puis divisées une fois). Les chiffres d'une version du corpus à l'autre portent sur des textes différents : ils ne se comparent qu'au sein d'une même version.

### Corpus 2.0 (actuel)

Measured on 2026-12-04: corpus version 2.0, 200 documents per type, corpus seed 42, scan at 200 dpi, OCR at 300 dpi, engine `tesseract 5.3.4 (lang=fra, psm=3)`, default normalization (NFC, whitespace). Command: `python scripts/evaluate_ocr.py --n 200 --seed 42 --jobs 10`.

CER (character error rate):

| Level | `lease` | `sale_agreement` | `energy_certificate` | All types |
|---|---|---|---|---|
| `clean` | 0.20% | 0.20% | 0.65% | 0.31% |
| `light` | 0.18% | 0.21% | 0.60% | 0.29% |
| `medium` | 3.35% | 3.14% | 3.31% | 3.26% |
| `heavy` | 9.47% | 11.22% | 14.31% | 11.31% |

WER (word error rate):

| Level | `lease` | `sale_agreement` | `energy_certificate` | All types |
|---|---|---|---|---|
| `clean` | 1.01% | 1.16% | 3.24% | 1.57% |
| `light` | 0.89% | 1.18% | 2.92% | 1.46% |
| `medium` | 4.72% | 4.58% | 6.24% | 5.01% |
| `heavy` | 12.50% | 14.51% | 19.25% | 14.80% |

OCR time: `clean` 1.8 s/page, `light` 3.3 s/page, `medium` 3.3 s/page, `heavy` 3.3 s/page.

Lecture :

- **`clean` et `light` restent équivalents** (CER 0,31 % et 0,29 %).
- **`heavy` reste le niveau difficile** : CER 11,31 %, environ une erreur tous les 9 caractères. Le chiffre est plus bas qu'en 1.0 (14,25 %) pour les 3 types, mais les textes ne sont pas les mêmes ; la cause de l'écart n'a pas été analysée.
- **Les DPE gardent le CER le plus élevé en `clean`** (0,65 %), toujours avec l'exposant `²` lu `?`.

### Corpus 1.0 (modèle unique par type, avant #43)

Measured on 2026-12-04: corpus version 1.0, 200 documents per type, corpus seed 42, scan at 200 dpi, OCR at 300 dpi, engine `tesseract 5.3.4 (lang=fra, psm=3)`, default normalization (NFC, whitespace). Command: `python scripts/evaluate_ocr.py --n 200 --seed 42 --jobs 10`.

CER (character error rate):

| Level | `lease` | `sale_agreement` | `energy_certificate` | All types |
|---|---|---|---|---|
| `clean` | 0.13% | 0.21% | 0.62% | 0.27% |
| `light` | 0.14% | 0.16% | 0.63% | 0.26% |
| `medium` | 3.34% | 2.51% | 3.98% | 3.17% |
| `heavy` | 10.84% | 14.95% | 18.85% | 14.25% |

WER (word error rate):

| Level | `lease` | `sale_agreement` | `energy_certificate` | All types |
|---|---|---|---|---|
| `clean` | 0.72% | 1.24% | 3.82% | 1.58% |
| `light` | 0.80% | 0.89% | 3.50% | 1.41% |
| `medium` | 4.69% | 3.75% | 7.23% | 4.87% |
| `heavy` | 14.39% | 18.84% | 24.01% | 18.14% |

OCR time: `clean` 600 pages, 1.9 s/page, `light` 600 pages, 3.7 s/page, `medium` 600 pages, 3.9 s/page, `heavy` 600 pages, 3.8 s/page.

Lecture :

- **`clean` et `light` sont équivalents** (CER 0,27 % et 0,26 %) : la rotation légère, le bruit et la compression du niveau `light` ne gênent pas Tesseract.
- **L'erreur augmente fortement en `heavy`** : CER 14,25 %, soit environ une erreur tous les 7 caractères. Ces pages ont toutes un tampon, un pli et du flou (voir le tableau des opérations plus haut).
- **Les DPE ont le CER le plus élevé, même en `clean`** (0,62 %) : sur 5 DPE `clean` examinés, les erreurs viennent surtout de l'exposant `²` lu `?` (`m²`, `kWh/m²/an`, `CO2/m²/an`, 3 fois par document) et de `€` lu `£`. Les DPE étant les documents les plus courts (environ 94 mots), chaque erreur pèse davantage. Les surfaces (`m²`) font partie des entités à extraire : l'extraction devra tolérer cette erreur ou la corriger.
- **Temps** : de 1,9 à 3,9 s par page sur un cœur (Tesseract limité à un thread par processus, 10 processus).

## OCR avec prétraitement

Choix du prétraitement et des réglages de Tesseract selon le protocole de l'[ADR 0006](docs/adr/0006-ocr-preprocessing.md), fixé avant toute mesure : 18 configurations comparées sur un corpus de **validation** distinct (graine 7, 30 documents par type), une seule retenue, puis mesurée une fois sur le corpus de **test** (graine 42, celui de la mesure de référence). Le premier choix (`deskew+median+otsu`) a été fait sur la validation du corpus 1.0 et ne s'est pas confirmé sur le test du corpus 2.0 ; le choix a été refait sur la validation du corpus 2.0 ([ADR 0009](docs/adr/0009-ocr-preprocessing-corpus-2.md)) : `median`, avec `psm 3`.

### Résultat sur le corpus de test, corpus 2.0, choix de l'ADR 0009 (actuel)

Measured on 2026-12-13: corpus version 2.0, 200 documents per type, corpus seed 42, scan at 200 dpi, OCR at 300 dpi, engine `tesseract 5.3.4 (lang=fra, psm=3)`, default normalization (NFC, whitespace). Command: `python scripts/evaluate_ocr.py --n 200 --seed 42 --psm 3 --jobs 10 --preprocess none median`.

CER (character error rate):

| Level | `none` | `median` |
|---|---|---|
| `clean` | 0.31% | 0.28% |
| `light` | 0.29% | 0.29% |
| `medium` | 3.26% | 3.21% |
| `heavy` | 11.31% | 10.39% |

WER (word error rate):

| Level | `none` | `median` |
|---|---|---|
| `clean` | 1.57% | 1.43% |
| `light` | 1.46% | 1.39% |
| `medium` | 5.01% | 4.90% |
| `heavy` | 14.80% | 13.71% |

Relative change of the CER compared with `none` (negative: fewer errors):

| Level | `median` |
|---|---|
| `clean` | -8% |
| `light` | -1% |
| `medium` | -1% |
| `heavy` | -8% |

OCR time: `none` 2.5 s/page, `median` 2.6 s/page.

Lecture :

- **La colonne `none` reproduit exactement la mesure de référence du corpus 2.0.**
- **Gain sur le CER** : de 3,79 % à 3,54 % sur toutes les pages (moyenne des 4 niveaux), soit −6,6 %. Le filtre médian aide sur `heavy` (−8 %) et `clean` (−8 %), et ne dégrade aucun niveau, contrairement à `deskew+median+otsu` (+6 % sur `medium`).
- **Pas de gain de temps** : 2,6 s par page contre 2,5. Les temps varient d'une exécution à l'autre selon la charge de la machine (3,5 s par page pour `none` le 2026-12-04, 2,5 s ici) ; seuls les temps d'une même exécution se comparent.
- **Gain du test plus grand que celui de la validation** (−6,6 % contre −4,3 %), à l'inverse du corpus 1.0 (−4,1 % contre −13,7 %). Sur 90 documents de validation, l'écart entre configurations voisines reste de l'ordre du hasard de l'échantillon.

### Résultat sur le corpus de test, corpus 2.0, choix de l'ADR 0006

Measured on 2026-12-04: corpus version 2.0, 200 documents per type, corpus seed 42, scan at 200 dpi, OCR at 300 dpi, engine `tesseract 5.3.4 (lang=fra, psm=3)`, default normalization (NFC, whitespace). Command: `python scripts/evaluate_ocr.py --n 200 --seed 42 --psm 3 --jobs 10 --preprocess none deskew+median+otsu`.

CER (character error rate):

| Level | `none` | `deskew+median+otsu` |
|---|---|---|
| `clean` | 0.31% | 0.28% |
| `light` | 0.29% | 0.27% |
| `medium` | 3.26% | 3.47% |
| `heavy` | 11.31% | 11.26% |

WER (word error rate):

| Level | `none` | `deskew+median+otsu` |
|---|---|---|
| `clean` | 1.57% | 1.49% |
| `light` | 1.46% | 1.45% |
| `medium` | 5.01% | 5.00% |
| `heavy` | 14.80% | 14.13% |

Relative change of the CER compared with `none` (negative: fewer errors):

| Level | `deskew+median+otsu` |
|---|---|
| `clean` | -9% |
| `light` | -6% |
| `medium` | +6% |
| `heavy` | -0% |

OCR time: `none` 3.5 s/page, `deskew+median+otsu` 2.1 s/page.

Lecture :

- **La colonne `none` reproduit exactement la mesure de référence du corpus 2.0** (section « OCR sans prétraitement ») : Tesseract est déterministe et le corpus se régénère à l'identique.
- **Plus de gain sur le CER** : de 3,79 % à 3,82 % sur toutes les pages (moyenne des 4 niveaux), soit +0,7 %. Le gain de −4,1 % mesuré sur le corpus 1.0 venait surtout de `heavy` (−6 %), où il disparaît (−0 %) ; `medium` reste dégradé (+6 %).
- **Le gain de temps demeure** : 2,1 s par page au lieu de 3,5 (−40 %).
- **Conséquence** : le choix du prétraitement, fait sur la validation du corpus 1.0, ne se confirme pas sur le corpus 2.0 pour la qualité. Il a été refait dans #53 sur la validation du corpus 2.0 (ADR 0009).

### Résultat sur le corpus de test, corpus 1.0

Measured on 2026-12-04: corpus version 1.0, 200 documents per type, corpus seed 42, scan at 200 dpi, OCR at 300 dpi, engine `tesseract 5.3.4 (lang=fra, psm=3)`, default normalization (NFC, whitespace). Command: `python scripts/evaluate_ocr.py --n 200 --seed 42 --psm 3 --jobs 10 --preprocess none deskew+median+otsu`.

CER (character error rate):

| Level | `none` | `deskew+median+otsu` |
|---|---|---|
| `clean` | 0.27% | 0.24% |
| `light` | 0.26% | 0.26% |
| `medium` | 3.17% | 3.31% |
| `heavy` | 14.25% | 13.41% |

WER (word error rate):

| Level | `none` | `deskew+median+otsu` |
|---|---|---|
| `clean` | 1.58% | 1.26% |
| `light` | 1.41% | 1.40% |
| `medium` | 4.87% | 4.83% |
| `heavy` | 18.14% | 16.48% |

Relative change of the CER compared with `none` (negative: fewer errors):

| Level | `deskew+median+otsu` |
|---|---|
| `clean` | -11% |
| `light` | +1% |
| `medium` | +5% |
| `heavy` | -6% |

OCR time: `none` 4.6 s/page, `deskew+median+otsu` 2.8 s/page.

Lecture :

- **La colonne `none` reproduit exactement la mesure de référence du corpus 1.0**.
- **Gain faible sur le CER** : de 4,49 % à 4,30 % sur toutes les pages (moyenne des 4 niveaux, qui portent sur les mêmes documents), soit −4,1 %. Le prétraitement aide sur `heavy` (−6 %) et `clean` (−11 %), mais dégrade `medium` (+5 %).
- **Gain plus net sur le temps** : 2,8 s par page au lieu de 4,6 (−39 %), car Tesseract n'a plus à binariser la page.
- **Écart avec la validation** : sur la validation, la même configuration gagnait 13,7 % (de 5,21 % à 4,49 %). La meilleure de 18 configurations choisie sur 90 documents profite en partie du hasard de cet échantillon ; le chiffre à retenir est celui du test.

### Détail de la validation, corpus 2.0 (actuel, comparaison étape par étape)

Choix refait sur le corpus 2.0 ([ADR 0009](docs/adr/0009-ocr-preprocessing-corpus-2.md)), avec les mêmes candidats et le même critère que l'ADR 0006.

Avec `psm 3` (mode par défaut de Tesseract) :

Measured on 2026-12-13: corpus version 2.0, 30 documents per type, corpus seed 7, scan at 200 dpi, OCR at 300 dpi, engine `tesseract 5.3.4 (lang=fra, psm=3)`, default normalization (NFC, whitespace). Command: `python scripts/evaluate_ocr.py --n 30 --seed 7 --psm 3 --jobs 10 --preprocess none deskew median otsu adaptive deskew+otsu deskew+adaptive deskew+median+otsu deskew+median+adaptive`.

CER (character error rate):

| Level | `none` | `deskew` | `median` | `otsu` | `adaptive` | `deskew+otsu` | `deskew+adaptive` | `deskew+median+otsu` | `deskew+median+adaptive` |
|---|---|---|---|---|---|---|---|---|---|
| `clean` | 0.30% | 0.30% | 0.28% | 0.28% | 0.29% | 0.28% | 0.29% | 0.26% | 0.27% |
| `light` | 0.27% | 0.27% | 0.27% | 0.29% | 0.28% | 0.27% | 0.27% | 0.26% | 0.26% |
| `medium` | 4.48% | 4.67% | 4.39% | 4.62% | 7.77% | 4.71% | 8.64% | 4.43% | 6.75% |
| `heavy` | 13.35% | 13.14% | 12.67% | 13.63% | 44.19% | 13.30% | 33.68% | 13.27% | 26.58% |

WER (word error rate):

| Level | `none` | `deskew` | `median` | `otsu` | `adaptive` | `deskew+otsu` | `deskew+adaptive` | `deskew+median+otsu` | `deskew+median+adaptive` |
|---|---|---|---|---|---|---|---|---|---|
| `clean` | 1.58% | 1.58% | 1.37% | 1.53% | 1.64% | 1.53% | 1.64% | 1.41% | 1.52% |
| `light` | 1.40% | 1.42% | 1.31% | 1.49% | 1.44% | 1.49% | 1.50% | 1.40% | 1.43% |
| `medium` | 6.16% | 6.37% | 6.07% | 6.34% | 17.64% | 6.46% | 15.96% | 6.04% | 10.95% |
| `heavy` | 17.01% | 15.89% | 16.18% | 17.52% | 73.39% | 16.27% | 68.79% | 16.01% | 57.89% |

Relative change of the CER compared with `none` (negative: fewer errors):

| Level | `deskew` | `median` | `otsu` | `adaptive` | `deskew+otsu` | `deskew+adaptive` | `deskew+median+otsu` | `deskew+median+adaptive` |
|---|---|---|---|---|---|---|---|---|
| `clean` | +0% | -7% | -7% | -4% | -7% | -4% | -12% | -8% |
| `light` | -2% | -3% | +5% | +2% | -0% | -2% | -6% | -6% |
| `medium` | +4% | -2% | +3% | +73% | +5% | +93% | -1% | +51% |
| `heavy` | -2% | -5% | +2% | +231% | -0% | +152% | -1% | +99% |

OCR time: `none` 2.4 s/page, `deskew` 2.6 s/page, `median` 2.5 s/page, `otsu` 1.3 s/page, `adaptive` 1.7 s/page, `deskew+otsu` 1.4 s/page, `deskew+adaptive` 1.6 s/page, `deskew+median+otsu` 1.4 s/page, `deskew+median+adaptive` 1.6 s/page.

Avec `psm 6` (page lue comme un seul bloc), CER seulement :

Measured on 2026-12-13: corpus version 2.0, 30 documents per type, corpus seed 7, scan at 200 dpi, OCR at 300 dpi, engine `tesseract 5.3.4 (lang=fra, psm=6)`, default normalization (NFC, whitespace). Command: `python scripts/evaluate_ocr.py --n 30 --seed 7 --psm 6 --jobs 10 --preprocess none deskew median otsu adaptive deskew+otsu deskew+adaptive deskew+median+otsu deskew+median+adaptive`.

CER (character error rate):

| Level | `none` | `deskew` | `median` | `otsu` | `adaptive` | `deskew+otsu` | `deskew+adaptive` | `deskew+median+otsu` | `deskew+median+adaptive` |
|---|---|---|---|---|---|---|---|---|---|
| `clean` | 0.29% | 0.29% | 0.25% | 0.27% | 0.29% | 0.27% | 0.29% | 0.25% | 0.28% |
| `light` | 0.26% | 0.25% | 0.26% | 0.27% | 0.28% | 0.26% | 0.30% | 0.25% | 0.27% |
| `medium` | 1.59% | 1.49% | 1.54% | 1.81% | 13.08% | 1.80% | 9.81% | 1.80% | 3.81% |
| `heavy` | 64.67% | 65.85% | 47.44% | 61.03% | 108.47% | 60.46% | 36.44% | 43.15% | 27.60% |

OCR time: `none` 2.8 s/page, `deskew` 2.9 s/page, `median` 2.7 s/page, `otsu` 1.6 s/page, `adaptive` 2.5 s/page, `deskew+otsu` 1.7 s/page, `deskew+adaptive` 1.8 s/page, `deskew+median+otsu` 1.6 s/page, `deskew+median+adaptive` 1.6 s/page.

Lecture :

- **Configuration retenue : `psm 3` avec `median`** (CER moyen 4,40 % contre 4,60 % sans prétraitement, soit −4,3 %). L'ancien choix `deskew+median+otsu` arrive deuxième (4,56 %), 0,15 point derrière, au-delà de la marge d'égalité de 0,05 point.
- **Le filtre médian reste l'étape la plus utile sur `heavy`** (−5 % seul avec `psm 3`), mais l'effet est plus faible qu'en 1.0 (−15 %).
- **`psm 6` échoue toujours sur `heavy`** (CER 64,7 % sans prétraitement) tout en restant le meilleur mode sur `medium` (1,6 % contre 4,5 %).
- **Le seuil adaptatif dégrade toujours l'OCR** avec ses réglages par défaut (+231 % sur `heavy` avec `psm 3`).
- **Le filtre médian ne fait pas gagner de temps** (2,5 s par page contre 2,4) : seule la binarisation `otsu` raccourcit l'OCR, parce que Tesseract n'a plus à binariser la page.

### Détail de la validation, corpus 1.0 (comparaison étape par étape)

Avec `psm 3` (mode par défaut de Tesseract) :

Measured on 2026-12-04: corpus version 1.0, 30 documents per type, corpus seed 7, scan at 200 dpi, OCR at 300 dpi, engine `tesseract 5.3.4 (lang=fra, psm=3)`, default normalization (NFC, whitespace). Command: `python scripts/evaluate_ocr.py --n 30 --seed 7 --psm 3 --jobs 10 --preprocess none deskew median otsu adaptive deskew+otsu deskew+adaptive deskew+median+otsu deskew+median+adaptive`.

CER (character error rate):

| Level | `none` | `deskew` | `median` | `otsu` | `adaptive` | `deskew+otsu` | `deskew+adaptive` | `deskew+median+otsu` | `deskew+median+adaptive` |
|---|---|---|---|---|---|---|---|---|---|
| `clean` | 0.26% | 0.26% | 0.31% | 0.24% | 0.36% | 0.24% | 0.36% | 0.27% | 0.26% |
| `light` | 0.24% | 0.24% | 0.22% | 0.26% | 0.30% | 0.27% | 0.29% | 0.26% | 0.26% |
| `medium` | 3.99% | 3.95% | 4.15% | 4.05% | 7.85% | 4.02% | 8.68% | 4.27% | 6.95% |
| `heavy` | 16.34% | 15.98% | 13.89% | 16.52% | 46.90% | 16.14% | 38.03% | 13.17% | 29.96% |

WER (word error rate):

| Level | `none` | `deskew` | `median` | `otsu` | `adaptive` | `deskew+otsu` | `deskew+adaptive` | `deskew+median+otsu` | `deskew+median+adaptive` |
|---|---|---|---|---|---|---|---|---|---|
| `clean` | 1.54% | 1.54% | 1.46% | 1.46% | 1.99% | 1.46% | 1.99% | 1.29% | 1.50% |
| `light` | 1.35% | 1.37% | 1.20% | 1.47% | 1.66% | 1.53% | 1.68% | 1.36% | 1.53% |
| `medium` | 5.97% | 5.74% | 6.06% | 6.04% | 18.27% | 5.88% | 16.99% | 6.01% | 11.86% |
| `heavy` | 20.52% | 19.03% | 18.07% | 21.12% | 76.17% | 19.59% | 71.58% | 16.74% | 62.14% |

Relative change of the CER compared with `none` (negative: fewer errors):

| Level | `deskew` | `median` | `otsu` | `adaptive` | `deskew+otsu` | `deskew+adaptive` | `deskew+median+otsu` | `deskew+median+adaptive` |
|---|---|---|---|---|---|---|---|---|
| `clean` | +0% | +20% | -5% | +40% | -5% | +40% | +4% | +0% |
| `light` | -3% | -9% | +6% | +23% | +10% | +17% | +7% | +6% |
| `medium` | -1% | +4% | +2% | +97% | +1% | +118% | +7% | +74% |
| `heavy` | -2% | -15% | +1% | +187% | -1% | +133% | -19% | +83% |

OCR time: `none` 5.1 s/page, `deskew` 5.4 s/page, `median` 5.1 s/page, `otsu` 2.7 s/page, `adaptive` 4.1 s/page, `deskew+otsu` 2.9 s/page, `deskew+adaptive` 3.1 s/page, `deskew+median+otsu` 2.8 s/page, `deskew+median+adaptive` 3.1 s/page.

Avec `psm 6` (page lue comme un seul bloc), CER seulement :

Measured on 2026-12-04: corpus version 1.0, 30 documents per type, corpus seed 7, scan at 200 dpi, OCR at 300 dpi, engine `tesseract 5.3.4 (lang=fra, psm=6)`, default normalization (NFC, whitespace). Command: `python scripts/evaluate_ocr.py --n 30 --seed 7 --psm 6 --jobs 10 --preprocess none deskew median otsu adaptive deskew+otsu deskew+adaptive deskew+median+otsu deskew+median+adaptive`.

CER (character error rate):

| Level | `none` | `deskew` | `median` | `otsu` | `adaptive` | `deskew+otsu` | `deskew+adaptive` | `deskew+median+otsu` | `deskew+median+adaptive` |
|---|---|---|---|---|---|---|---|---|---|
| `clean` | 0.21% | 0.21% | 0.24% | 0.20% | 0.27% | 0.20% | 0.27% | 0.24% | 0.23% |
| `light` | 0.24% | 0.22% | 0.22% | 0.25% | 0.29% | 0.24% | 0.30% | 0.23% | 0.24% |
| `medium` | 1.62% | 1.50% | 1.54% | 1.87% | 12.53% | 1.72% | 9.92% | 1.76% | 4.19% |
| `heavy` | 98.63% | 97.62% | 58.46% | 92.72% | 169.54% | 91.84% | 51.12% | 56.56% | 27.13% |

OCR time: `none` 6.6 s/page, `deskew` 6.7 s/page, `median` 5.9 s/page, `otsu` 3.8 s/page, `adaptive` 6.2 s/page, `deskew+otsu` 3.9 s/page, `deskew+adaptive` 4.0 s/page, `deskew+median+otsu` 3.4 s/page, `deskew+median+adaptive` 3.4 s/page.

Lecture :

- **`psm 6` échoue sur `heavy`** (CER 98,6 % sans prétraitement) alors qu'il est le meilleur mode sur `medium` (1,6 % contre 4,0 %).
- **Le seuil adaptatif, avec ses réglages par défaut, dégrade l'OCR** à tous les niveaux (+187 % sur `heavy` avec `psm 3`).
- **Le filtre médian est l'étape la plus utile sur `heavy`** (−15 % seul) ; le redressement seul change peu (−2 %), les rotations restant sous 3°.

## Classification — référence TF-IDF

Protocole fixé par [ADR 0008](docs/adr/0008-classification-protocol.md) avant tout entraînement : réglages choisis sur la validation (graine 7), corpus de test (graine 42) lu une seule fois. Les tableaux sont produits par `scripts/evaluate_classifier.py`. Entrées : texte natif du document entier (`full`), extraits de 5 ou 20 mots consécutifs (5 par document), et texte OCR du document entier scanné au niveau `medium` ou `heavy` (Tesseract `psm 3`, sans prétraitement, lu dans le cache de `scripts/cache_ocr.py`). Les modèles sont entraînés sur du texte natif seulement.

Measured on 2026-12-14: corpus version 2.0; train seed 1 (300 per type), validation seed 7 (100 per type), test seed 42 (200 per type); 5400 training samples; model family `tfidf`, scikit-learn 1.9.1; bootstrap of documents, 1000 draws, seed 0. OCR inputs: `tesseract 5.3.4 (lang=fra, psm=3)`, preprocessing `none`, scan at 200 dpi, OCR at 300 dpi, cache of `scripts/cache_ocr.py`. Command: `python scripts/evaluate_classifier.py --model tfidf`.

Validation (macro F1), used to choose the settings:

| Candidate | `full` | `excerpt-5` | `excerpt-20` | `ocr-medium` | `ocr-heavy` | Mean |
|---|---|---|---|---|---|---|
| `tfidf(c=0.3, ngram_max=1, sublinear_tf=True)` | 100.0% | 89.5% | 99.7% | 100.0% | 100.0% | 97.8% |
| `tfidf(c=1, ngram_max=1, sublinear_tf=True)` | 100.0% | 90.2% | 99.9% | 100.0% | 100.0% | 98.0% |
| `tfidf(c=3, ngram_max=1, sublinear_tf=True)` | 100.0% | 90.7% | 99.9% | 100.0% | 100.0% | 98.1% |
| `tfidf(c=10, ngram_max=1, sublinear_tf=True)` | 100.0% | 90.4% | 99.9% | 100.0% | 100.0% | 98.1% |
| `tfidf(c=0.3, ngram_max=2, sublinear_tf=True)` | 100.0% | 90.9% | 99.9% | 100.0% | 100.0% | 98.2% |
| `tfidf(c=1, ngram_max=2, sublinear_tf=True)` | 100.0% | 91.7% | 100.0% | 100.0% | 100.0% | 98.3% |
| `tfidf(c=3, ngram_max=2, sublinear_tf=True)` | 100.0% | 92.1% | 100.0% | 100.0% | 100.0% | 98.4% |
| `tfidf(c=10, ngram_max=2, sublinear_tf=True)` (retained) | 100.0% | 92.5% | 100.0% | 100.0% | 100.0% | 98.5% |

Test, retained model `tfidf(c=10, ngram_max=2, sublinear_tf=True)`:

| Input | Samples | Accuracy | Macro F1 | Macro F1, 95% interval |
|---|---|---|---|---|
| `full` | 600 | 100.0% | 100.0% | 100.0% – 100.0% |
| `excerpt-5` | 3000 | 92.2% | 92.2% | 91.2% – 93.1% |
| `excerpt-20` | 3000 | 100.0% | 100.0% | 99.9% – 100.0% |
| `ocr-medium` | 600 | 100.0% | 100.0% | 100.0% – 100.0% |
| `ocr-heavy` | 600 | 100.0% | 100.0% | 100.0% – 100.0% |

| `full`: true \ predicted | lease | sale | DPE |
|---|---|---|---|
| lease | 200 | 0 | 0 |
| sale | 0 | 200 | 0 |
| DPE | 0 | 0 | 200 |

| `excerpt-5`: true \ predicted | lease | sale | DPE |
|---|---|---|---|
| lease | 878 | 53 | 69 |
| sale | 44 | 904 | 52 |
| DPE | 6 | 10 | 984 |

| `excerpt-20`: true \ predicted | lease | sale | DPE |
|---|---|---|---|
| lease | 999 | 0 | 1 |
| sale | 0 | 1000 | 0 |
| DPE | 0 | 0 | 1000 |

| `ocr-medium`: true \ predicted | lease | sale | DPE |
|---|---|---|---|
| lease | 200 | 0 | 0 |
| sale | 0 | 200 | 0 |
| DPE | 0 | 0 | 200 |

| `ocr-heavy`: true \ predicted | lease | sale | DPE |
|---|---|---|---|
| lease | 200 | 0 | 0 |
| sale | 0 | 200 | 0 |
| DPE | 0 | 0 | 200 |

Inference on CPU, batches of 64: `full` 0.11 ms/sample, `excerpt-20` 0.02 ms/sample; model size 1052 KB (pickle).

Lecture :

- **Sur le document entier et sur 20 mots, la référence ne se trompe presque pas** (100 % ; une seule erreur sur 3 000 extraits de 20 mots). Ces deux entrées ne laissent pas de marge pour départager TF-IDF et CamemBERT sur du texte natif.
- **Sur 5 mots, l'exactitude est de 92,2 %** (IC 95 % du F1 macro : 91,2–93,1 %). Les extraits de DPE sont les mieux reconnus (984 sur 1 000) ; les erreurs viennent surtout des baux (122) et des compromis (96), répartis entre les deux autres types.
- **Entraîner sur des extraits change beaucoup le résultat sur 5 mots** : 92,2 % ici, contre 59,1 % pour le modèle de la [mesure de difficulté](#difficulté-du-corpus), entraîné sur 600 documents entiers seulement. Les deux mesures ne sont pas strictement comparables (autres réglages : bigrammes et C = 10 ici ; 5 400 échantillons d'entraînement), mais l'écart montre que la difficulté mesurée en #43 dépendait surtout de l'absence d'extraits à l'entraînement.
- **Le choix entre candidats est serré** : la moyenne de validation va de 97,8 % à 98,5 % (96,4 % à 97,5 % sans les entrées OCR), et l'écart vient seulement de `excerpt-5`. Les bigrammes gagnent à chaque valeur de C ; l'écart entre C = 3 et C = 10 (0,1 point) est plus petit que l'intervalle de confiance.
- **Le texte OCR du document entier est toujours bien classé** (600 sur 600 en `medium` comme en `heavy`), alors que le CER atteint 11,3 % sur `heavy`. Un document entier garde assez de mots intacts pour que le type se reconnaisse, comme sur le texte natif. Ces deux entrées ne départageront donc pas TF-IDF et CamemBERT non plus ; il faudrait des extraits courts du texte OCR, qui ne sont pas prévus par l'ADR 0008.
- **L'ajout des entrées OCR ne change pas le choix** : elles valent 100 % pour les 8 candidats, donc seul `excerpt-5` départage les réglages, comme avant.
- **Le coût est faible** : 0,11 ms par document entier sur CPU (0,14 ms à la mesure précédente : les temps varient d'une exécution à l'autre) et un modèle de 1 052 Ko. Ce sont les valeurs de référence pour la comparaison avec CamemBERT (#59).

## Arbitrage fournisseurs LLM

| Fournisseur | Coût / doc | Latence p95 | Confidentialité | Conformité schéma |
|---|---|---|---|---|
| API propriétaire | | | données sortantes — incompatible RGPD sur pièces notariales | |
| Auto-hébergé (Ollama) | | | données locales | |
