# Architecture Decision Records

An ADR records one significant design decision: its context, the options considered, the choice made and its consequences. ADRs are never rewritten: a decision that changes gets a new ADR that supersedes the old one.

| ADR | Title | Status |
|---|---|---|
| [0001](0001-synthetic-document-generation.md) | Design of the synthetic document generator | Accepted |
| [0002](0002-scan-simulation.md) | Design of the scan simulation | Accepted |
| [0003](0003-page-routing.md) | Routing PDF pages between the text layer and OCR | Accepted |
| [0004](0004-text-error-rates.md) | Definition of the character and word error rates | Accepted |
| [0005](0005-ocr-engines.md) | OCR engines behind an interface, Tesseract first | Accepted |
| [0006](0006-ocr-preprocessing.md) | Preprocessing of scanned pages and choice of the OCR settings | Accepted; choice superseded by 0009 |
| [0007](0007-text-variation.md) | Variation of the wording and layout of synthetic documents | Accepted |
| [0008](0008-classification-protocol.md) | Evaluation protocol of the document classifiers | Accepted |
| [0009](0009-ocr-preprocessing-corpus-2.md) | OCR preprocessing chosen again on corpus 2.0 | Accepted |

Template: copy an existing ADR and keep the sections *Context*, *Decision*, *Alternatives considered*, *Consequences*.
