# ADR 0004 — Definition of the character and word error rates

- Status: Accepted
- Date: 2026-12-04
- Issue: #35 (sub-issue of #3)

## Context

The OCR baseline (#36) and the preprocessing gain (#37) are reported as CER and WER in `METRICS.md`. These numbers are only comparable if the metric is defined once, in one place, with four questions answered:

1. **What counts as an error?** The generated text has one line per paragraph; an OCR output breaks lines where the page does and may double spaces. Case, accents and punctuation matter for extraction (`Dupont` vs `DUPONT`, `850,00` vs `850.00`).
2. **How is a corpus rate computed?** Pages have 90 to 180 words.
3. **What happens with an empty reference?**
4. **Speed.** Evaluations will compare thousands of pages (600 documents × 4 scan levels × several preprocessing variants).

## Decision

1. **Rate = (substitutions + deletions + insertions) / reference length**, from a minimal edit script (Levenshtein). Characters for CER, whitespace-separated words for WER.
2. **Normalization before counting, in a `TextNormalizer`.** Always: Unicode NFC, every run of whitespace replaced by one space, trimmed. Options, off by default: `lowercase`, `remove_accents`, `remove_punctuation`. Case, accents and punctuation therefore count unless a result says otherwise.
3. **Counts, then rates.** `char_errors` and `word_errors` return an `ErrorCounts` model (substitutions, deletions, insertions, reference length) that adds up with `+` and `sum`. The corpus rate is total errors / total reference length (micro average).
4. **Empty reference: counts are valid, the rate raises `ValueError`.**
5. **rapidfuzz** computes the edit scripts; the tests check it against a pure Python implementation on random strings.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| jiwer | Common for WER and built on rapidfuzz, but it applies its own text transformations, which the project would have to pin and document; a thin module of our own keeps the definition and the counts in one place |
| Own pure Python edit distance | No dependency, but 0.27 s per page against about 10 ms: close to an hour for one evaluation of the planned size |
| Mean of page rates (macro average) | A short page with one error weighs as much as a long page; corpus results would depend on how pages are cut |
| No normalization | Every line break would count as an error, so the CER would measure layout as much as reading |
| Lowercase and remove punctuation by default | Hides errors that matter for extraction (amounts, dates, names); kept as options for analysis |
| Rate `0.0` (or `1.0`) for an empty reference | Any fixed value would bias the corpus rate; with counts, empty pages still add their insertions to the corpus total |

## Consequences

- Every CER and WER in `METRICS.md` comes from the same functions; a result obtained with normalization options must state them in its protocol.
- Results can be broken down (by page, document type, scan level, operation) and recombined without loss, by adding counts.
- Word segmentation is by whitespace only: `l'acquéreur` is one word, and a punctuation mark attached to a word makes it a different word unless removed.
- The rate can exceed 1, which can surprise when reading a table; documented in [ingestion.md](../ingestion.md).
- One more dependency (rapidfuzz, MIT) in the `ingestion` extra.
