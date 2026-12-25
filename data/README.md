# Signal to Pipeline v2 data inventory

The machine-readable [catalog](catalog.json) is the authoritative admission gate. Only publisher-sourced, observed datasets with `status: approved` can be downloaded or used in the active training code.

| Workspace | Source | Current v2 role |
|---|---|---|
| Olist | Olist Marketing Funnel | Seller lead scoring / recorded outcomes |
| Olist | Olist E-commerce | Seller RFM segmentation / delivered-order gross merchandise value |
| Online retailer | UCI Online Shoppers | Observed purchase conversion |
| Iranian telecom | UCI Iranian Churn | Prospective churn benchmark |
| Portuguese bank | UCI Bank Marketing | Telephone response benchmark |

The exact source links, data provenance, archive hashes, table counts, missing values and duplicate counts are recorded in [the catalog](catalog.json) and [the measured audit](../reports/v2/dataset_audit.json). Raw archives under `data/raw/<dataset>/source.zip` are ignored by Git. Olist sources belong to one business and can only be joined through the publisher's documented keys; this milestone uses them separately. Do not join unrelated business records.

## Blocked sources

- **X Education:** verify a credible primary-source statement of real-record origin; do not train until reviewed.
- **KKBox:** accept competition terms on the official Kaggle page and obtain the files through an authorized account. Confirm permitted use and a chronological observation/label window before training.
- **Google GA4:** obtain authorized real event exports from a participating business. Do not use the obfuscated merchandise demo as a source of actual company events under the current strict policy.
- **Real customer messages:** request authorized, de-identified real inbound inquiries or real campaign replies, label actual intent with human review, and retain source provenance. Suggested metadata: conversation/thread ID, observed timestamp, source, reviewed label and authorized text. Do not invent messages or labels.
- **Bitext:** excluded because the publisher describes a hybrid synthetic dataset. The previous trained model is not used.
- **Fictional CRM / MPSynthetics:** excluded. No artificial operational records, mock campaigns, synthetic balancing (including SMOTE), or fabricated outcomes.

## Licensing and privacy

UCI datasets list CC BY 4.0 licensing; cite their original authors and data cards when publishing. For Olist, review the publisher's current Kaggle license/conditions before redistribution or commercial use. Public datasets are benchmarks, not permission to contact historical subjects or link them to live prospects. Store partner-company and contact-level information privately. Publish only allowed aggregate evidence.

Source data may be anonymized if it represents observed activity, but altered or generated fields must not be used as evidence. In particular, Olist review text is not used for NLP because named organizations were replaced by the publisher.
