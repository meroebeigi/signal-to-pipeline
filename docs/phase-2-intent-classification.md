# Phase 2 — Step 7: NLP intent classification

## Objective

Create an NLP classifier that identifies the purpose of an incoming customer message and provides a confidence-aware suggestion for workflow review. The Bitext source is hybrid synthetic customer-service language, not an independently labelled SaaS buying-intent corpus. The learned 27-class support classifier and the six-category B2B routing prototype are therefore evaluated separately.

## Step 1 — Prepare and audit the source

| Property | Result |
|---|---:|
| Original instructions | 26,872 |
| Exact duplicate instruction strings | 2,237 |
| Duplicates removed after normalization | 2,800 |
| Conflicting normalized instruction labels | 0 |
| Cleaned unique instructions | 24,072 |
| Intent classes | 27 |
| Template groups | 14,456 |
| Groups with multiple labels | 2 |
| Largest template group | 39 |

Use instruction as the sole input. Exclude the response, flags and category from model features. The label is intent. The original source file and its hash are preserved under data/raw. [Source and license](../data/ADDITIONAL_DATASETS.md).

Normalize Unicode to NFKC, casefold, retain placeholder types (for instance the order number token), remove punctuation and collapse whitespace. Remove exact normalized duplicates, and remove ambiguous normalized texts only if they have conflicting labels (none found). Build a coarse near-template signature by removing common politeness/function words, sorting and deduplicating remaining tokens. Identical signatures share a partition. Multilabel template groups remain together. This method reduces template overlap but cannot guarantee that all semantically similar paraphrases are disjoint.

## Step 2 — Group-disjoint split

Five stratified group folds with seed 42. The first fold becomes test, the second is validation and the remaining three form training.

| Partition | Instructions | Template groups | Classes |
|---|---:|---:|---:|
| Training | 14,443 | 8,673 | 27 |
| Validation | 4,814 | 2,892 | 27 |
| Test | 4,815 | 2,891 | 27 |

All groups are disjoint between partitions, and each partition contains every class. Keep vocabulary, IDF weights and model fitting inside training records. The dataset includes template-generated language and close paraphrases may remain across distinct signature groups; there is no real-time or external-domain validation.

## Step 3 — Train and select NLP models

TF-IDF weights tokens by their frequency within a request and downweights common terms across training messages. Word n-grams recognize phrases; character n-grams help recognize spelling and inflection variants, including cases where full words differ.

Compare:
- Word unigram/bigram TF-IDF with min document frequency 2, max 30,000 features, and multinomial regularized logistic regression.
- Word features plus character 3–5-gram TF-IDF (min document frequency 3, max 35,000 features) with character weight 0.65 and the same logistic classifier.

Both use sublinear term frequency and a maximum of 500 logistic solver iterations. No deep pretrained language model was needed for this specific text benchmark. Choose the family by validation macro F1, before comparing test results.

| Model | Validation accuracy | Validation macro F1 | Test accuracy | Test macro F1 |
|---|---:|---:|---:|---:|
| Word TF-IDF + logistic regression | 98.94% | 0.9889 | 98.92% | 0.9877 |
| Word + character TF-IDF + logistic regression | 99.65% | 0.9965 | **99.50%** | **0.9942** |

The combined word/character pipeline is selected. Held-out macro precision is 0.9951, macro recall 0.9934 and weighted F1 0.9950.

![Intent model comparison](../analysis/results/intent/intent_model_comparison.png)

## Step 4 — Evaluate intent-specific performance

All 27 source classes are present in test. The weakest class by F1 is cancel_order (0.9630), followed by change_order (0.9676). The row-normalized confusion matrix displays the distribution of predicted labels within each actual class. The full integer matrix and per-class precision, recall and F1 are exported.

![Per-class F1](../analysis/results/intent/support_per_class_f1.png)

![Support confusion matrix](../analysis/results/intent/support_confusion_matrix.png)

The high scores demonstrate discrimination within the synthetic support dataset under the stated split. They do not establish deployment accuracy for real customer language, unfamiliar industries, or B2B buying intent.

## Step 5 — Confidence review policy

The maximum predicted class probability is used as a model-confidence heuristic, not as a calibrated reliability guarantee.

Evaluate thresholds 0.00–0.95 in increments of 0.05 on validation. Initial coverage-based selection accepted all validation records at zero; to preserve a meaningful uncertainty review, enforce a design minimum of 0.50. Select the highest coverage above that floor with at least 90% accepted validation accuracy and at least 50% coverage. This floor is a prototype policy choice, not a threshold optimized on test outcomes.

| Metric at selected threshold 0.50 | Validation | Test |
|---|---:|---:|
| Accepted records | 4,724 | 4,721 |
| Accepted coverage | 98.13% | 98.05% |
| Accuracy among accepted | 99.94% | 99.85% |
| Sent to review | 90 | 94 |

![Confidence review tradeoff](../analysis/results/intent/confidence_review_tradeoff.png)

An external-domain input can still receive a confident wrong prediction. Therefore all B2B suggestions require manual review, even if a support probability exceeds the threshold.

## Step 6 — Separate B2B intent routing exercise

Create an independently authored, deliberately small set of 48 fictional SaaS messages with eight examples per route: demo request, pricing question, product research, support, renewal/cancellation and unknown. This is an illustrative design exercise authored for the same project, not an independent external test corpus. The support classifier is applied to each message only as additional context. The B2B route is assessed using an explicit deterministic phrase policy: a single matched label family proposes that route; overlapping labels or no matching family become unknown. Every suggestion requires review. This routing policy was set before its first scenario evaluation.

| Expected route | Correct / total |
|---|---:|
| Demo request | 8 / 8 |
| Pricing question | 8 / 8 |
| Product research | 7 / 8 |
| Support | 7 / 8 |
| Renewal/cancellation | 8 / 8 |
| Unknown | 8 / 8 |
| Total | **46 / 48** |

The illustrative routing accuracy is 95.83%; macro F1 is 0.9593. Ten messages were routed as unknown. Two missed cases were an implicit multilingual-support question and a stopped integration that matched both product research and support. Both were safely referred for review rather than silently promoted. Only three of the 48 B2B messages reached the support classifier's 0.50 confidence threshold, reinforcing the domain mismatch. No B2B labels were used to train the support model or tune its confidence threshold.

![B2B routing confusion matrix](../analysis/results/intent/b2b_scenario_confusion.png)

The original [fictional scenarios](../data/demo/b2b_intent_scenarios.csv) and [routing outcomes](../analysis/results/intent/b2b_scenario_results.csv) are committed as project-authored data; Bitext raw and row-level predictions remain local.

## Step 7 — Connect intent to the platform

| Intent | Suggested action after confirmation |
|---|---|
| Demo request | Record a verified intent event and create a Sales/Partnerships review task; qualification follows documented lifecycle rules |
| Pricing question | Prepare approved product/pricing information for individual outreach review |
| Product research | Suggest relevant product materials and a nurture task |
| Support | Assign a service follow-up rather than treating it as purchase intent |
| Renewal/cancellation | Create a retention review task and check customer status |
| Unknown or multiple signals | Ask the responsible owner to clarify |

The intent event should store timestamp, source, extracted intent label, relevant model version, confidence where applicable, matched phrase families and human review status. The backend verifies brand/role authorization and idempotent event handling. The B2B router exposes deterministic matched families and does not invent a probability. Model Lab will retain source and test-scope information; the AI assistant can summarize verified intent evidence without asserting customer motivation.

## Step 8 — Reproduce and inspect artifacts

Run from the project root after placing Bitext data at data/raw/support-intent/intent.csv:

```bash
python analysis/intent_classification.py
```

- [Training code](../analysis/intent_classification.py)
- [Jupyter notebook](../analysis/intent_classification.ipynb)
- [Model pipeline and metadata](../models/intent/)
- [Aggregate evaluation and figures](../analysis/results/intent/)
- Local cleaned source and per-record test predictions: data/processed/support_intent_clean.csv and data/processed/support_intent_test_predictions.csv.

Scikit-learn version 1.10.0. Saved vectorizer and classifier contain fitted feature vocabulary and weights; matching environment versions are recommended. Only trusted local artifacts should be loaded. Source license CDLA Sharing 1.0; raw dataset remains excluded from Git. Public deployment must verify applicable dataset/model distribution terms.

Validation: 24,072 unique normalized instructions, no template group overlap between train/validation/test, all 27 classes present, model reload reproduces stored predictions and per-record confidence, confusion matrix reconciles to 4,815, and all 48 original B2B scenarios receive a review decision. The notebook orchestrates the executed training script.

Next step: churn prediction using the documented telecom prediction window and separate synthetic B2B SaaS examples.
