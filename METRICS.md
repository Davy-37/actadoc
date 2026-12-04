# Métriques mesurées

Valeurs mesurées, avec leur date et leur protocole. Une case vide correspond à une métrique pas encore mesurée.

| Bloc | Métrique | Valeur | Date | Protocole |
|---|---|---|---|---|
| OCR | CER sans prétraitement (Tesseract, tous types) | 0,27 % `clean` · 0,26 % `light` · 3,17 % `medium` · 14,25 % `heavy` | 2026-12-04 | [OCR](#ocr-sans-prétraitement), 2 400 pages |
| OCR | CER avec prétraitement | | | |
| OCR | Gain relatif du prétraitement | | | |
| Classification | Exactitude, référence TF-IDF | | | |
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

Measured on 2026-11-24: 200 documents per type, corpus seed 42, Faker 40.63.0. Command: `python scripts/corpus_stats.py --n 200 --seed 42`.

| Type | Documents | Words (min / mean / max) | PDF pages (min / mean / max) | Entities |
|---|---|---|---|---|
| `lease` | 200 | 174 / 179.0 / 184 | 1 / 1.0 / 1 | 1800 |
| `sale_agreement` | 200 | 166 / 169.8 / 177 | 1 / 1.0 / 1 | 1800 |
| `energy_certificate` | 200 | 90 / 94.0 / 99 | 1 / 1.0 / 1 | 1400 |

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

## OCR sans prétraitement

Mesure de référence de l'OCR, sur le corpus synthétique décrit plus haut, scanné aux 4 niveaux. Réglages par défaut de Tesseract (non ajustés), sans prétraitement d'image : c'est la base de comparaison du prétraitement (#37). Définition des taux : [ADR 0004](docs/adr/0004-text-error-rates.md) (erreurs additionnées sur toutes les pages, puis divisées une fois).

Measured on 2026-12-04: 200 documents per type, corpus seed 42, scan at 200 dpi, OCR at 300 dpi, engine `tesseract 5.3.4 (lang=fra, psm=3)`, default normalization (NFC, whitespace). Command: `python scripts/evaluate_ocr.py --n 200 --seed 42 --jobs 10`.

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

## Arbitrage fournisseurs LLM

| Fournisseur | Coût / doc | Latence p95 | Confidentialité | Conformité schéma |
|---|---|---|---|---|
| API propriétaire | | | données sortantes — incompatible RGPD sur pièces notariales | |
| Auto-hébergé (Ollama) | | | données locales | |
