# Research proposal - draft

Pakistani online clothing sellers often receive repetitive product, availability
and policy questions in informal Roman Urdu. Spelling variation, code mixing,
ambiguous product references and changing commercial facts make grounded automated
answers difficult. This project will study these problems in a controlled fictional
catalog through a WhatsApp-first assistant with backend-verified tools.

The proposed comparisons are keyword versus multilingual vector retrieval,
raw versus conservatively normalized Roman Urdu, and current-price/stock
verification versus controlled stale offline evidence. Retrieval and answer quality
will be considered separately, alongside commercial errors, clarification behavior,
latency and actual usage cost.

The artifact will keep store identity and transactional rules outside the model.
Policies and stable descriptions will supply retrieved evidence, while current
commercial facts will come from backend functions. This enables controlled
freshness experiments without weakening deployed order validation.

The initial engineering set is synthetic and unreviewed. The next research phase
will review annotations, expand the catalog/query coverage, group related examples,
and freeze independent test families before tuning is finalized. Comparative
experiments are planned for the Version 0.4 artifact.

Potential contributions are a reviewed domain evaluation set, reproducible
conditions and an error taxonomy. The literature must be reviewed before claiming
novelty. Small-catalog results will be exploratory and will not establish real
customer conversion, revenue or broad language generalization.

See [protocol](protocol.md), [data card](data_card.md) and
[literature starting matrix](literature.csv). No results have been measured.
