# Phase 2, Step 5 — NLP-based customer issue routing and message screening

**Scope:** Independent historical text classification using genuine published customer narratives and labelled SMS messages. The exercise demonstrates intake triage, model comparison and confidence-based human review. Validated B2B SaaS buying-intent classification remains dependent on authorized, labelled SaaS messages.

## 1. Find and audit the sources

See the [real-message source audit and candidate decisions](phase-2-intent-data-audit.md). The selected primary dataset contains 117,214 actual consumer complaints from the CFPB database, distributed as a documented archived extract in *Supervised Machine Learning for Text Analysis in R* (Hvitfeldt and Silge). Select the 11,571 credit-card/prepaid-card narratives prior to any outcome response and predict the consumer-selected issue. The source includes promotional-offer complaints, card-acquisition complaints, fees, payment problems and account closure. These are service-topic intents as reported by consumers, and the original labels remain unchanged. The support questions are not evidence of sales qualification or intent to purchase our platform.

The second dataset is the official UCI SMS Spam Collection, with 5,574 genuine SMS records labelled ham or spam. It supports a separate message-screening experiment. It cannot determine whether a prospective customer has consented to marketing. The corpora are unrelated and never pooled for training.

The datasets were downloaded into ignored local raw-data folders, measured hashes and sizes registered, and two dedicated derived research contracts added. The eligibility guard verifies the source stream before loading. The PostgreSQL catalog gains only source/file metadata; generic training and operational model serving remain denied.

## 2. Clean and prepare text

- Restrict complaints to the stated source-native product and consented published narratives. Verify unique complaint IDs, complete dates, text and label.
- Normalize Unicode and case, replace URL, email, digit strings and repeated redaction markers with neutral tokens, strip other punctuation and normalize whitespace. Remove empty normalized messages.
- Group normalized strings when checking duplicates, preserving conflicting labels in their original group. Exact normalized matches cannot cross train, validation or test.
- Use only normalized text as a predictor. Dates establish evaluation partitions, not model inputs. IDs, company, location, complaint outcomes, consent metadata and source responses are excluded.
- Keep the raw and normalized texts, fitted vocabulary, fitted weights and individual predictions out of tracked outputs. Substitution does not guarantee removal of all identifying details. This research is local and aggregate-only.

## 3. Evaluation design

The CFPB sample contains exact receipt dates. Use train through June 30, 2019; validation July through August; test September 2019 through January 9, 2020. Purge normalized-text matches from later splits in chronological order. Learn supported class labels from training only and require at least 50 training rows per class. Report excluded labels and observations. This is a closed-label benchmark: unsupported labels are outside the evaluated routing set and require human review. Near-duplicate paraphrases could remain, and no verified person-disjoint grouping is possible.

SMS has no reliable timestamps; use stratified group folds to form approximate 60/20/20 train/validation/test partitions, with the normalized text signature as group. Retain the original distribution and verify zero cross-partition normalized-text overlap. It is not a chronological or verified sender-disjoint evaluation.

## 4. Model development

Fit a shared train-only word unigram/bigram TF-IDF vocabulary (24,000 maximum features, minimum document frequency two). Compare:

| Candidate | Method |
|---|---|
| Majority baseline | Training class proportions, highest prior label |
| Complement Naive Bayes | Sparse TF-IDF classifier, alpha 0.5 |
| Logistic Regression | Regularized balanced classifier of text features |
| PyTorch MLP | Train-only truncated SVD with 96 dimensions, hidden layers 128 and 64, ReLU and dropout, weighted cross-entropy, 25 epochs |

The vocabulary, dimensionality reduction and model weights are fitted on training only. Hyperparameters are fixed; use validation macro F1 for model selection and then report the held-out test results. No synthetic examples, external language-model-generated text, or source cross-joins are used.

Metrics include accuracy, macro F1 (equal importance for every class), weighted F1, log loss and top-three accuracy for the multiclass task. For binary SMS, top-three covers all classes and is not informative. Class-level precision, recall and F1, class counts and confusion matrices are saved. A separate selective classification experiment chooses the lowest confidence threshold covering the greatest validation volume while reaching at least 80% accepted accuracy and at least 30 accepted validation messages. If no setting satisfies the target, the research rule abstains from all messages. Report test coverage and accepted accuracy at this frozen threshold. Softmax scores are uncalibrated confidence indicators, and this policy does not demonstrate out-of-distribution detection or operational accuracy guarantees.

## 5. Held-out results

| Research dataset | Training | Validation | Test | Supported classes |
|---|---:|---:|---:|---:|
| CFPB complaint issue | 5,943 | 2,140 | 3,342 | 15 |
| UCI SMS screening | 3,344 | 1,114 | 1,114 | 2 |

The CFPB product scope has 209 repeated normalized rows and five conflicting signature groups. The chronological purge removes seven validation and 24 test rows. A further 64 training, 20 validation and 31 test observations have an issue outside the minimum-training-support label set. Fifteen of the original 22 labels remain, covering 11,425 scoped observations. The evaluated periods end June 30, August 31 and January 8 respectively. For SMS, two observations became empty after normalization, 478 normalized repeated rows remain grouped, and there are zero conflicting normalized signature groups. The cleaned corpus contains 4,825 ham and 747 spam labels. Both experiments have zero cross-partition normalized signature overlap.

### CFPB issue routing

| Candidate | Accuracy | Macro F1 | Weighted F1 | Top-three accuracy |
|---|---:|---:|---:|---:|
| Majority baseline | 23.16% | 2.51% | 8.71% | 46.86% |
| Complement Naive Bayes | 54.28% | 32.16% | 48.67% | 80.82% |
| TF-IDF Logistic Regression | 58.95% | 45.81% | 57.48% | 85.52% |
| PyTorch MLP | 53.83% | 44.91% | 54.18% | 81.75% |

The validation-selected logistic model has the strongest observed test macro F1 and top-three accuracy. Its test log loss is 1.398. The advertising/promotional-offer issue reaches 61.97% F1 (244 test records), getting a credit card 65.24% (289 records), and closing an account 56.64% (232 records). The purchase-shown-on-statement class reaches 80.43% F1. Rare and overlapping topics remain difficult: unexpected fees 8.33% F1 and investigation of an existing credit reporting problem 13.00%. This supports candidate ranking and human-assisted routing, not unattended resolution.

![CFPB held-out comparison](../analysis/results/v2/message-intent/cfpb_model_comparison.png)

![CFPB confusion matrix](../analysis/results/v2/message-intent/cfpb_confusion.png)

The plotted row and column indices correspond to the [original label key](../analysis/results/v2/message-intent/cfpb_label_key.csv). At the validation-selected confidence threshold of 0.42, 1,024/2,140 validation messages are accepted with 80.08% accuracy. On test, 1,630/3,342 (48.77%) are accepted with 76.69% accuracy. The latter is below the target, demonstrating distribution shift and the need for review of all routing suggestions before any deployed use. The unsupported classes were excluded from the closed-set benchmark and this confidence policy cannot establish detection of unknown intents.

![CFPB selective coverage](../analysis/results/v2/message-intent/cfpb_selective_coverage.png)

### SMS spam screening

| Candidate | Accuracy | Macro F1 | Weighted F1 |
|---|---:|---:|---:|
| Majority baseline | 86.62% | 46.42% | 80.42% |
| Complement Naive Bayes | 97.76% | 95.25% | 97.78% |
| TF-IDF Logistic Regression | 98.65% | 97.10% | 98.66% |
| PyTorch MLP | 97.31% | 94.41% | 97.36% |

Validation selects logistic regression. Its held-out spam precision is 94.67%, recall 95.30% and F1 94.98% on 149 spam test records; ham F1 is 99.22%. The chosen selective screening rule accepts all validation and test messages (threshold 0), with 98.65% test accuracy. This reflects the old, sampled SMS corpus, not present-day campaigns or real-time filtering accuracy. Sender identities and chronology are unavailable.

![SMS held-out comparison](../analysis/results/v2/message-intent/sms_model_comparison.png)

![SMS confusion matrix](../analysis/results/v2/message-intent/sms_confusion.png)

![SMS selective coverage](../analysis/results/v2/message-intent/sms_selective_coverage.png)

The per-class reports and full metrics are available in the results directory. A single held-out split for each source allows comparison on common partitions, but no fold variance or external validation is established.

## 6. Reproduction and integration

Run from the root using pandas, NumPy, scipy, scikit-learn, matplotlib, PyTorch and joblib.

    python analysis/v2/message_intent_models.py

The pipeline reads both audited data streams, performs data quality and eligibility checks, fits independent candidates, and writes aggregate results to [message-intent](../analysis/results/v2/message-intent/). The summary includes hashes, label set, partitions, selected models and confidence thresholds. Fitted model artifacts are ignored under data/processed/message-intent.

A future AI workspace can classify an authorized incoming message into a compatible source-native label, display its score, recommend routing for a human reviewer and expose the model version and data provenance. The proof of concept supports complaint issue routing and SMS filtering. Sales follow-up, demo request, pricing questions, competitor evaluation, rejection and unsubscribe intent require separately labelled SaaS data that establishes the applicable taxonomy, authorization, privacy, timestamp and consent conditions. The active application model registry remains unchanged until Model Lab integration and review.
