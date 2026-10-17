# Research protocol - draft, no experiments run

## Questions and contribution under investigation

Working title: Evaluating Roman Urdu Aware Retrieval and Tool Grounded Responses
for Ecommerce Conversational Agents.

- RQ1: keyword versus multilingual vector retrieval for descriptive queries.
- RQ2: raw versus normalized Roman Urdu under the same vector retriever.
- RQ3: live price/stock verification versus deliberately stale offline read evidence.
- RQ4: quality, latency and actual cost tradeoffs.

This is a proposed domain evaluation, not a novelty or state-of-the-art claim.
Image matching is a separate optional secondary study.

## Initial data and annotation

`datasets/development.json` contains 36 synthetic, **draft/unreviewed** cases in
29 query families against `data/demo/catalog.json` version `demo-0.0.1`.
Common dataset fields (catalog version, origin, annotation status, split and
default language) apply to each case; per-case language overrides that default.
Case fields include ID, family, raw query, category, expected action and relevant
product/policy IDs where known. Absent relevance lists are empty, not a claim
that unreviewed relevance judgments are complete.

These cases support engineering development only. They are not held-out test
data and have not been reviewed by fluent annotators. Expected actions represent
future capabilities, including some later-version/negative scope tests.
No actual customer messages, contact details or product photos are included.

Before evaluation, add the guide's full annotation schema: scenario ID, expected
facts, allowed tools, required clarification, expected state and adjudication/
review provenance. Seek two fluent reviewers for a subset or all examples.
Group paraphrases, spelling variants and scenario turns in the same split.
Do not promote these development families into a held-out test set after tuning.

The broader proposed study scale is 300-500 reviewed text queries and 50-100
multi-turn scenarios. Freeze the actual scale/splits and analysis plan before
final experiments; these sizes are not power guarantees.

## Registered candidate conditions (planned)

| ID | Retriever | Normalization | Live verification |
|---|---|---|---|
| A | Keyword | Off | On |
| B | Multilingual vectors | Off | On |
| C | Same vectors | On | On |
| D | Same vectors | On | Off, controlled stale **offline reads only** |

Keep the operational backend's transaction and authorization checks enabled in
every deployment. D must never become a customer-facing stale commercial path.
Use the same LLM, schema, context budget, retrieval k and generation settings
where possible. Select models and tune only on development data.

## Execution and reporting

Freeze catalog/source hashes, code/workflow versions, prompts, model identifiers,
embedding dimensions, dataset, retrieval parameters and seeds. Randomize/interleave
conditions and repeat generated answers (proposed three runs per case), saving all
runs rather than the best answer. Reset independent conversations, preserving
state within multi-turn scenarios. Log raw/normalized query, retrieval IDs/scores,
tool outputs, evidence versions, final reply, timings and actual usage.

Score retrieval Recall@5 and product Hit@5, factual correctness, commercial fact
error rate, unsupported claim rate, clarification correctness, Roman Urdu quality,
valid authorized order completion (when implemented), processing p50/p95 and actual
cost. Report denominators, category macro averages and family/scenario-grouped
paired uncertainty. Do not treat spelling variants/repeats as independent users.

Separate WhatsApp delivery latency from processing latency. Grade transactions
from database records, not persuasive chatbot wording. Use human labels, blind
review where feasible and an error taxonomy. A small shop demo cannot establish
general business conversion, revenue or broad multilingual safety.

## Reproducibility and validation

Run `python research\validate.py` from the root. The standard-library validator
checks fixture versions, required fields, unique IDs and referenced entities.
`python research\validate.py --write-manifest research\experiment_manifest.json`
updates SHA-256 fixture hashes. Keep JSON line endings LF across checkouts.
The manifest records planned conditions, `experiments_run: false`, `results: null`.
This is structural validation, not an AI experiment or human annotation check.

For engineering smoke checks only, `smoke_chat.py` runs six separate synthetic
queries against the actual shared assistant with an installed local Ollama model.
It records all replies/plans/errors and model/source provenance under ignored
`research/private`; use a unique output name. Routing/source assertions do not
score Roman Urdu or factual accuracy. This runner does not execute the registered
A-D conditions, complete human annotation or change `experiments_run: false` in
the research manifest. `review_sheet.py` builds a blind private grading sheet
from several run files and scores the filled sheet per model; this is engineering
review, not the registered annotation protocol. See the
[chatbot guide](../docs/modules/storefront-chat.md).

After any fixture edit regenerate the manifest and review it. Before final runs,
add a frozen test manifest, experiment runner, scoring rubric, result schema and
paper reproducibility package. Raw private outputs belong outside Git or in
`research/private`, not in public exports.

## Ethics and literature

Use only permitted synthetic/product material or consented anonymized examples;
document permissions and provider data sharing. No public customer identifiers.
Read and verify the full papers, exact citations and dataset licenses before
claiming related-work conclusions. Starting references (not yet reviewed):

- [Lewis et al., RAG](https://arxiv.org/abs/2005.11401).
- [Roman Urdu IR dataset/baseline](https://aclanthology.org/2025.lowresnlp-1.9/).

Create a literature matrix tracking task, dataset/license, retrieval method,
baseline, metrics and limitations during the next research iteration.
