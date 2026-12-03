# Problème, approche et métriques

## En bref

- **Problème** : un dossier immobilier (location, vente) contient des PDF hétérogènes, natifs ou scannés. Il faut y relever à la main les parties, montants, dates, surfaces et références cadastrales, puis vérifier qu'ils concordent d'une pièce à l'autre.
- **Approche** : une chaîne de traitement qui lit le PDF, reconnaît le type de document, extrait les informations avec un score de confiance, signale les incohérences et répond aux questions en citant le passage source. Quand la confiance est trop basse, le système s'abstient au lieu de deviner.
- **Évaluation** : chaque étape est mesurée séparément, sur un corpus synthétique dont les bonnes réponses sont connues, puis sur une cinquantaine de documents réels annotés.

| Bloc | En une phrase | Métrique principale |
|---|---|---|
| Génération | Fabrique des documents dont on connaît toutes les valeurs | Composition du corpus (mesurée) |
| Ingestion | Transforme un PDF, natif ou scanné, en texte | CER |
| Classification | Reconnaît bail, compromis ou DPE | F1 macro |
| Extraction | Relève les 6 types d'entités, avec une confiance fiable | F1 par type d'entité, ECE |
| Recherche | Retrouve les passages utiles à une question | Recall@5, MRR |
| Réponses LLM | Répond en citant ses sources, ou s'abstient | Conformité au schéma, abstention correcte |
| Anomalies | Repère les incohérences et documents altérés | Précision et rappel |
| Système | Traite un document de bout en bout | Latence p95 |

## 1. Le problème

**En bref** : relever et recouper des informations dans des PDF variés prend du temps, et une erreur sur un montant ou une date a des conséquences. Les outils génériques donnent du texte, pas des champs vérifiables.

Une vente ou une location réunit plusieurs pièces : bail ou compromis de vente, diagnostic de performance énergétique (DPE), parfois des annexes. Elles arrivent sous des formes différentes : PDF produits par un logiciel, scans de papier signé, photocopies tamponnées. La personne qui traite le dossier doit :

1. lire chaque pièce et relever les informations utiles (qui vend, qui achète, à quel prix, quelle surface, quelle date de signature) ;
2. vérifier que ces informations concordent entre les pièces (la surface du compromis et celle du DPE, par exemple) ;
3. retrouver un passage précis quand une question se pose (« quelle est la condition suspensive de prêt ? »).

Ce qui existe déjà couvre mal ce besoin :

- un **OCR seul** rend du texte brut : il ne dit pas où est le prix ni s'il est cohérent ;
- un **LLM seul** peut répondre à une question sur un document, mais il peut inventer une valeur, ne donne pas de score de confiance exploitable, et l'envoi de pièces notariales à une API externe pose un problème de confidentialité (RGPD).

ACTADOC traite ce besoin sur un périmètre volontairement restreint : 3 types de documents, 6 types d'entités, en français.

## 2. L'approche

**En bref** : une chaîne d'étapes indépendantes, chacune testable et mesurable à part. Chaque étape a été choisie pour un risque précis.

| Étape | Ce qu'elle fait | Pourquoi ce choix | Alternative écartée |
|---|---|---|---|
| Routage | Détecte si le PDF contient du texte ou seulement des images | Un PDF natif n'a pas besoin d'OCR : l'extraire directement évite d'ajouter des erreurs | Tout passer à l'OCR : plus simple, mais dégrade les PDF propres |
| Prétraitement + OCR | Redresse, nettoie, puis reconnaît le texte des scans | Les scans réels sont tournés, bruités, tamponnés ; le prétraitement réduit les erreurs de lecture | OCR sans prétraitement : sert de référence pour mesurer le gain |
| Classification | Attribue un type (bail, compromis, DPE) | Les entités à chercher dépendent du type de document | Règles par mots-clés : fragiles dès que la mise en page change |
| Extraction | Repère les entités et leur position, avec un score de confiance | La position permet de citer la source ; la confiance permet de décider quand s'abstenir | Demander les champs à un LLM : pas de position fiable, pas de confiance calibrée |
| Recherche | Découpe les textes en passages, les indexe, retrouve les plus pertinents | Le LLM ne reçoit que des passages réels, qu'il doit citer | Envoyer tout le dossier au LLM : coûteux, et rien n'oblige à citer |
| Reranking | Réordonne les passages trouvés avec un modèle plus précis | Améliore l'ordre des premiers résultats pour un coût limité à quelques passages | Utiliser seulement le modèle de recherche : plus rapide, moins précis |
| Réponse LLM | Produit une réponse structurée et validée, avec citations | Une sortie validée par un schéma (Pydantic) est exploitable par du code | Texte libre : impossible à vérifier automatiquement |
| Anomalies | Compare les valeurs entre pièces, détecte les altérations | C'est la vérification que fait aujourd'hui une personne à la main | – |

Trois choix transverses :

- **Corpus synthétique à étiquettes natives** : les documents sont générés en insérant des valeurs connues, donc la bonne réponse est connue à la position près, sans annotation manuelle ni donnée personnelle. Détails : [generation.md](generation.md).
- **Abstention** : en dessous d'un seuil de confiance, le système répond « non trouvé » et laisse la décision à une personne. Le seuil est fixé sur des données de validation, jamais sur le jeu de test.
- **Confidentialité** : les documents réels ne quittent pas la machine. Le coût, la latence et la confidentialité de chaque fournisseur de LLM (API externe ou modèle local via Ollama) sont comparés dans [METRICS.md](../METRICS.md).

## 3. Les métriques, bloc par bloc

**En bref** : chaque métrique répond à la question « qu'est-ce qui coûte cher si cette étape se trompe ? ». Les métriques plus générales, ou faites pour d'autres tâches, ont été écartées.

### Génération — composition du corpus

- **Mesuré** : nombre de documents, de mots, de pages et d'entités par type ; répartition des classes DPE ; part des pages touchées par chaque dégradation. Voir [METRICS.md](../METRICS.md).
- **Pourquoi** : toutes les autres métriques sont calculées sur ce corpus. Sa composition explique une partie des résultats : par exemple, il n'y a que 200 références cadastrales contre 1 400 montants.

### Ingestion — CER et WER

- **Définition** : le CER (*character error rate*) est le nombre minimal de caractères à insérer, supprimer ou remplacer pour passer du texte lu au texte attendu, divisé par la longueur du texte attendu. Le WER fait le même calcul sur les mots. Mesurés avant et après prétraitement, par niveau de dégradation.
- **Pourquoi le CER** : les entités sont courtes. Un seul caractère faux suffit à rendre faux un montant (« 1 250 » lu « 1 280 ») ou une référence cadastrale. Le CER compte précisément ces erreurs.
- **Pourquoi aussi le WER** : il est plus parlant pour la lisibilité du texte et pour la recherche, qui travaille sur des mots.
- **Écarté** : BLEU, fait pour la traduction, tolère des différences de formulation qui sont des erreurs ici ; une note « document correct / incorrect », qui ne dit pas combien d'erreurs il reste.

### Classification — exactitude et F1 macro

- **Définition** : l'exactitude est la part de documents bien classés. Le F1 macro calcule le F1 de chaque classe puis en fait la moyenne, chaque classe comptant autant.
- **Pourquoi** : le corpus synthétique est équilibré (200 documents par type), mais un dossier réel ne l'est pas forcément. Le F1 macro fait apparaître une classe mal reconnue même si elle est rare, ce que l'exactitude peut masquer. La comparaison TF-IDF / CamemBERT indique si le modèle plus lourd apporte assez pour justifier son coût.
- **Écarté** : l'exactitude seule (voir ci-dessus) ; l'AUC, qui juge l'ordre des scores et pas la décision finale.

### Extraction — F1 par type d'entité, ECE et erreur à 90 % de couverture

- **F1 par type d'entité** : une entité est correcte si son type et sa valeur normalisée sont exacts (« 1 250,00 € » et « 1250.00 » sont la même valeur). Le F1 combine la précision (les valeurs extraites sont justes) et le rappel (les valeurs présentes sont trouvées).
  - *Pourquoi par type* : les types sont déséquilibrés. Une moyenne globale serait dominée par les montants et les dates et masquerait une mauvaise performance sur les références cadastrales.
  - *Pourquoi la valeur normalisée* : ce qui compte est la valeur, pas sa mise en forme.
  - *Écarté* : le F1 par token (crédit partiel pour une entité à moitié trouvée), car un montant à moitié juste est faux.
- **ECE** (*expected calibration error*) : les prédictions sont regroupées par niveau de confiance ; dans chaque groupe, on compare la confiance moyenne et la part réelle de bonnes réponses. L'ECE est l'écart moyen, pondéré par la taille des groupes. Mesuré avant et après recalibrage.
  - *Pourquoi* : le score de confiance sert à décider quand s'abstenir. Si le modèle annonce 90 % et n'a raison que 70 % du temps, le seuil d'abstention ne protège de rien.
  - *Écarté* : la log-loss et le score de Brier, qui mélangent qualité de classement et calibration (le Brier peut être ajouté en complément).
- **Erreur à 90 % de couverture** : on garde les 90 % de prédictions les plus confiantes et on mesure leur taux d'erreur.
  - *Pourquoi* : c'est la question pratique : « si le système traite seul 90 % des cas et transmet les autres, combien d'erreurs reste-t-il ? ».

### Recherche et reranking — Recall@5, MRR, latence

- **Recall@5** : part des questions pour lesquelles au moins un passage pertinent figure dans les 5 premiers résultats.
  - *Pourquoi* : le LLM ne voit que les premiers passages. Si le bon passage n'y est pas, la réponse ne peut pas être juste ni citée correctement.
- **MRR** (*mean reciprocal rank*) : moyenne de 1 / rang du premier passage pertinent.
  - *Pourquoi* : à Recall@5 égal, il vaut mieux que le bon passage soit premier ; c'est ce que le reranking doit améliorer.
- **Latence** : le reranking ajoute du calcul ; son gain en Recall@5 et MRR est comparé à son surcoût en millisecondes.
- **Écarté** : le NDCG, utile quand la pertinence a plusieurs niveaux, alors que le jeu d'évaluation la note en pertinent / non pertinent ; la précision@5, car quelques passages non pertinents dans le contexte gênent peu le LLM, alors qu'un passage manquant l'empêche de répondre.

### Réponses LLM — conformité au schéma, abstention, coût

- **Conformité au schéma** : part des réponses qui passent la validation Pydantic. Une réponse non conforme ne peut pas être exploitée par le reste de la chaîne.
- **Abstention correcte hors corpus** : sur des questions dont la réponse n'est pas dans le dossier, part des cas où le système dit ne pas savoir. C'est la mesure directe des réponses inventées.
- **Coût, latence et confidentialité par fournisseur** : pour choisir entre une API externe et un modèle local en connaissance de cause.
- **Écarté** : BLEU et ROUGE, qui comparent des formulations et pénalisent une réponse juste mais écrite autrement ; l'évaluation par un autre LLM, possible en complément, mais coûteuse et elle-même biaisée.

### Anomalies — précision et rappel

- **Définition** : des documents sont altérés volontairement (montant modifié entre deux pièces, classe DPE incohérente avec la consommation). La précision est la part des alertes justifiées ; le rappel, la part des altérations détectées.
- **Pourquoi les deux** : trop d'alertes et personne ne les lit (précision) ; une altération manquée est le cas que l'outil doit éviter (rappel).
- **Écarté** : l'exactitude, car les documents altérés sont rares : un système qui ne signale jamais rien aurait une exactitude élevée.

### Système — latence de bout en bout (p95)

- **Définition** : temps de traitement d'un document complet, au 95e centile (95 % des documents sont traités en moins de ce temps).
- **Pourquoi le p95 et pas la moyenne** : quelques documents lents (scans de plusieurs pages) passent inaperçus dans une moyenne, alors que ce sont eux qui font attendre.

## 4. Ce que les métriques ne montrent pas

**En bref** : de bons chiffres sur le corpus synthétique ne garantissent pas les mêmes sur des documents réels, et 50 documents réels laissent une marge d'incertitude importante.

- **Écart synthétique / réel** : les documents générés sont plus réguliers que les vrais (une seule mise en page, une seule page, scans simplifiés ; voir [LIMITATIONS.md](../LIMITATIONS.md)). Chaque métrique sera donc mesurée sur les deux corpus, et l'écart publié.
- **Petit corpus réel** : avec 50 documents, une erreur de plus fait varier l'exactitude de 2 points. Les résultats sur le corpus réel seront donnés avec un intervalle de confiance (bootstrap).
- **Une métrique par étape** : une étape peut être bonne seule et la chaîne complète moins bonne, car les erreurs se cumulent (une erreur d'OCR devient une erreur d'extraction). La latence de bout en bout et l'évaluation des réponses finales mesurent la chaîne entière.

Les valeurs mesurées sont dans [METRICS.md](../METRICS.md), au fur et à mesure que les blocs sont terminés.
