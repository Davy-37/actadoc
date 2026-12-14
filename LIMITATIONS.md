# Limites connues

Limites connues du projet, mises à jour à chaque bloc.

## Par conception

- Corpus majoritairement synthétique. L'écart avec le corpus réel (50 documents annotés) est mesuré dans [METRICS.md](METRICS.md) ; il constitue la limite principale du projet.
- Français uniquement, 3 types de documents, 6 types d'entités.
- Aucune donnée réelle sensible : les documents « réels » sont des pièces publiques ou anonymisées.
- Volume de l'ordre de la centaine de documents. Aucune conclusion sur le passage à l'échelle.

## Non testé

_(à compléter au fil des blocs)_

## Simplifications assumées

- **Condition suspensive étiquetée `termination_clause`** : dans les compromis de vente, la condition suspensive de prêt (la vente ne naît pas si le prêt est refusé) partage l'étiquette des clauses résolutoires (fin d'un contrat existant). Le modèle ne distingue donc pas ces deux mécanismes juridiques.
- **Compromis de vente limités aux appartements en copropriété** : la surface Carrez n'est obligatoire que pour les lots de copropriété ; les maisons, sans surface Carrez, ne sont pas générées.
- **Distribution des classes DPE non réaliste** : consommation et émissions sont tirées uniformément, d'où environ 48 % de classes F et G sur 200 documents, contre environ 17 % dans le parc français. Ce corpus sert à évaluer l'extraction ; ses proportions ne décrivent pas le parc.
- **Classe, consommation et émissions du DPE non étiquetées** : elles ne font pas partie des 6 types d'entités ; elles servent aux contrôles de cohérence (anomalies), pas à l'extraction.
- **Coûts annuels du DPE simplifiés** : un prix unique de 0,12 € par kWh d'énergie primaire, sans distinguer les énergies (électricité, gaz, fioul).
- **Mise en page unique et sobre** : pas de tableaux, logos, signatures manuscrites ni annexes. Les documents réels sont visuellement plus variés.
- **Variantes de rédaction écrites à la main et en nombre limité** : pour chacun des 3 types, 4 titres, 2 ou 3 formulations ou mises en page par bloc, un ordre de sections variable et 3 à 6 parties facultatives. Les actes réels varient bien plus (rédacteurs, modèles d'agences, clauses particulières), et les vrais DPE contiennent des tableaux et des étiquettes graphiques absents ici.
- **Documents d'une seule page** : les 600 documents mesurés tiennent sur une page A4 (voir [METRICS.md](METRICS.md)). Le découpage en pages, les en-têtes répétés et les entités coupées entre deux pages ne sont pas testés.
- **Type de document reconnaissable sur un texte entier** : sur le corpus synthétique, une régression logistique sur TF-IDF reconnaît le type de 100 % des documents entiers, avant comme après la variation du texte (voir [METRICS.md](METRICS.md)). La classification n'est donc discriminante que sur des extraits courts, sur du texte OCR dégradé ou sur le corpus réel.
- **Robustesse à l'OCR mesurée sur des documents entiers seulement** : la référence TF-IDF classe correctement 100 % des textes OCR de documents entiers, même au niveau `heavy` (CER 11,3 %). Les extraits courts de texte OCR, plus proches d'une page mal lue ou d'un fragment, ne sont pas mesurés, et le corpus réel (#6) non plus.
- **Types d'entités déséquilibrés** : 200 références cadastrales (compromis de vente uniquement) contre 1 400 montants ; une moyenne du F1 masquerait la classe rare.
- **Scans simulés simples** : une seule couche de gris (pas de couleur, donc un tampon rouge devient gris), tampons dessinés avec une police OpenCV sans accents, plis rectilignes, pas de taches, de pages coupées ni d'agrafes. Le réalisme doit être vérifié sur le corpus réel (#6) ; l'écart d'OCR synthétique/réel sera mesuré dans METRICS.md.
- **Niveaux de dégradation définis par le projet** : `light`, `medium`, `heavy` sont des réglages choisis à la main pour comparer des résultats entre eux ; ils ne correspondent à aucune norme de qualité de scan.
- **Routage natif / OCR fondé sur le seul nombre de caractères** : une page est lue depuis sa couche texte si celle-ci compte au moins 25 caractères visibles. Un PDF scanné qui contient déjà une couche OCR (PDF « interrogeable ») est donc lu avec cette couche, erreurs comprises, et une couche texte mal encodée (caractères qui ne correspondent pas aux glyphes affichés) donne un texte faux. Le seuil a été choisi sur le corpus synthétique (510 à 872 caractères par page native, 0 par page scannée) ; il doit être vérifié sur le corpus réel (#6).
- **Césure en fin de ligne conservée** : dans la couche texte d'un PDF, un trait d'union en fin de ligne est gardé (`docu-ment`), car rien ne distingue une césure d'un trait d'union qui fait partie du mot (`Navarro-les-Bains`).
- **WER fondé sur un découpage par espaces** : `l'acquéreur` compte pour un seul mot, et un mot suivi d'un signe de ponctuation (`signé.`) diffère du mot seul, sauf si la ponctuation est retirée par la normalisation. Les WER publiés ne sont donc comparables qu'à normalisation identique, indiquée dans le protocole.
- **Prétraitement OCR dépendant de la version du corpus** : `deskew+median+otsu`, choisi sur le corpus 1.0, ne réduisait plus le CER sur le corpus 2.0 (+0,7 %). Le choix refait sur le corpus 2.0 (`median`, ADR 0009) réduit le CER de 6,6 % sur le test, sans gain de temps. Une nouvelle version du corpus demande une nouvelle validation.
- **OCR de référence non ajusté** : Tesseract tourne avec ses réglages par défaut (`psm 3`, modèle `fra` de tessdata 4.1.0). Sur les scans `heavy`, le CER atteint 11 % (corpus 2.0). L'exposant `²` est lu `?` sur les DPE, même sans dégradation (voir [METRICS.md](METRICS.md)).
- **Prétraitement choisi sur des scans simulés** : le filtre `median` a été retenu sur un corpus de validation synthétique (ADR 0009). Son effet sur de vrais scans (taches, couleurs, papier jauni) n'est pas mesuré avant le corpus réel (#6).
- **Seuil adaptatif et `psm 6` non ajustés** : avec leurs réglages par défaut, le seuil adaptatif dégrade l'OCR à tous les niveaux et `psm 6` échoue sur les scans `heavy` (CER 98 %). Leurs paramètres (taille de bloc, décalage) n'ont pas été explorés ; ces résultats ne valent que pour les réglages testés.
- **Octets des PDF reproductibles sur une même machine seulement** : les polices viennent du système, donc deux machines produisent des PDF différents (mise en page, glyphes). Le texte et la vérité terrain, eux, sont identiques.

## Hors périmètre — non revendiqué

Fine-tuning de LLM (LoRA / QLoRA) · exploitation en production sous charge réelle · expertise métier notariale, juridique ou financière · agents autonomes et orchestration multi-agents · multilingue.
