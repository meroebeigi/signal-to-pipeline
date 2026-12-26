window.MODEL_LAB_CATALOG = {
  "version": "2.0-research-1",
  "scope": "Private read-only research evidence; no serving or operational scoring",
  "local_explanations": {
    "file": "data/processed/model-lab/individual_explanations.json",
    "sha256": "3d4d1cc185eea5f706e46862336824a0782784da075f8bcc8431c6f795749da6"
  },
  "experiments": [
    {
      "id": "olist_seller_segments",
      "version": "2.0-research-1",
      "title": "Olist seller segments",
      "source_id": "olist_ecommerce",
      "contract_id": "seller_segmentation",
      "source_url": "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
      "license": "CC BY-NC-SA 4.0",
      "target": "RFM clusters",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "recency_days",
        "frequency_orders",
        "merchandise_value"
      ],
      "input_fingerprints": {
        "items": "0bc4d068c4fe38cbb01bd90e8746e3c613fe7b4baef75fab7b0e329701c3e279",
        "orders": "8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf",
        "sellers": "1f643d2b950373b85735e7794b20986f528d7a000432e7c6f9bcbb44d0846a0e"
      },
      "contract_sha256": "fb9235a1b59ff07ee3d99ec32f1c644775c63f053697ffa91e5b5c70f35de4dd",
      "split_policy": "Observed purchases and deliveries before cutoff; one row per entity; noncommercial descriptive research only.",
      "selected_model": "kmeans",
      "partition": {
        "included": 2944,
        "cutoff": "2018-09-01"
      },
      "artifact": {
        "path": "data/processed/olist-research/seller_kmeans.joblib",
        "sha256": "66cebe210d343af0ee677dd4db379a44c5dd0f235b661504bc0b27b5499e0cc8",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/olist-models/seller_cluster_profiles.csv",
        "sha256": "ae0b9d3786b6cc18fa3a1aadcc6e1390103675756b33ebb80ffe3c15c588f264"
      },
      "chart": {
        "path": "analysis/results/v2/olist-models/seller_cluster_profiles.png",
        "sha256": "c11e0a8690285d049ca08e679e9b0f68640ae16ed00186d00c661bc7b39edf87"
      },
      "metrics": [
        {
          "total_source_entities": 3095,
          "included": 2944,
          "excluded": 151,
          "selected_k": 2,
          "silhouette": 0.4079790748039955,
          "seed_stability_ari": 1.0
        }
      ],
      "limitations": "Descriptive marketplace segmentation; cluster profiles and silhouette, no supervised probability or SHAP.",
      "explanations": []
    },
    {
      "id": "olist_customer_segments",
      "version": "2.0-research-1",
      "title": "Olist customer segments",
      "source_id": "olist_ecommerce",
      "contract_id": "customer_segmentation",
      "source_url": "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
      "license": "CC BY-NC-SA 4.0",
      "target": "RFM clusters",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "recency_days",
        "frequency_orders",
        "merchandise_value"
      ],
      "input_fingerprints": {
        "items": "0bc4d068c4fe38cbb01bd90e8746e3c613fe7b4baef75fab7b0e329701c3e279",
        "orders": "8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf",
        "customers": "983a422239e1712ded753b3bf9ecf47dc73f144d306029dcfa99e70a226883d2"
      },
      "contract_sha256": "68fae4e1cd1863e3a53c76715ef1a9e562db61e9eea48384afb8c759faac3c3b",
      "split_policy": "Observed purchases and deliveries before cutoff; one row per entity; noncommercial descriptive research only.",
      "selected_model": "kmeans",
      "partition": {
        "included": 93040,
        "cutoff": "2018-09-01"
      },
      "artifact": {
        "path": "data/processed/olist-research/customer_kmeans.joblib",
        "sha256": "6cdd38662b42c72ea128bacbabe2a8c46bb0e10188a8f72b69096ab688d68e5e",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/olist-models/customer_cluster_profiles.csv",
        "sha256": "e82e1ade635a2692ac61d9f8ea49466f59e2361484cd5cf7d97437a018b12d31"
      },
      "chart": {
        "path": "analysis/results/v2/olist-models/customer_cluster_profiles.png",
        "sha256": "8cc22e1436f7062ac47bd81c6dc7af55dcd7e832b24ba54c18922240cab4491e"
      },
      "metrics": [
        {
          "total_source_entities": 96096,
          "included": 93040,
          "excluded": 3056,
          "selected_k": 2,
          "silhouette": 0.7138413269911792,
          "seed_stability_ari": 1.0
        }
      ],
      "limitations": "Descriptive marketplace segmentation; cluster profiles and silhouette, no supervised probability or SHAP.",
      "explanations": []
    },
    {
      "id": "olist_observed_win",
      "version": "2.0-research-1",
      "title": "Olist observed-win ranking",
      "source_id": "olist_funnel",
      "contract_id": "observed_record_linkage_90d",
      "source_url": "https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist",
      "license": "CC BY-NC-SA 4.0",
      "target": "Recorded win link within 90 days",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "origin",
        "landing_page_id",
        "contact_weekday",
        "contact_month"
      ],
      "input_fingerprints": {
        "mql": "5537753b7549ce4068e52e2402c29f2773c5375fc0575520ae8f3f301f666573",
        "deals": "1433f402d8fff00ca167579de641d9525f6e846368958c166f699ef1b0c31f3d"
      },
      "contract_sha256": "3955a931662523a93174695c12e8dd487cf9a11a4a7ef0f8b100aa79cc5808c1",
      "split_policy": "Train contacts before 2018-02-01; 90-day separation; test contacts from 2018-05-02 onward.",
      "selected_model": "logistic (research capacity candidate)",
      "partition": {
        "valid_records": 7999,
        "recorded_wins_90d": 690,
        "excluded_invalid_elapsed": 1,
        "training_records": 3143,
        "training_recorded_wins": 142,
        "gap_records": 3578,
        "test_records": 1278,
        "test_recorded_wins": 108,
        "capacity": 256,
        "target": "released record linkage; unknown actual disposition for unrecorded outcomes",
        "test_start": "2018-05-02",
        "train_end": "2018-01-31"
      },
      "artifact": {
        "path": "data/processed/olist-research/observed_scoring.joblib",
        "sha256": "7c2e15c0910b57125f9e27b61440c19b245a10e0bb4b41c8218067a338749f08",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/olist-models/scoring_metrics.csv",
        "sha256": "f1e06ddacb0b5eeeccaac3e12a2ab2ce1c40d8e63c7219c254a8b531247d5860"
      },
      "chart": {
        "path": "analysis/results/v2/olist-models/scoring_lift.png",
        "sha256": "f6bd08b6ad18dcb08be253d16d053c3a1c4a0424b78a3ccbe11942649f77e814"
      },
      "metrics": [
        {
          "model": "prevalence",
          "average_precision": 0.0845070423,
          "roc_auc": 0.5,
          "brier": 0.0789122368,
          "precision_at_20pct": 0.0845070423,
          "lift_at_20pct": 1.0
        },
        {
          "model": "smoothed_rules",
          "average_precision": 0.1568421664,
          "roc_auc": 0.7020220006,
          "brier": 0.0765496,
          "precision_at_20pct": 0.18359375,
          "lift_at_20pct": 2.1725260417
        },
        {
          "model": "logistic",
          "average_precision": 0.1632287476,
          "roc_auc": 0.709354226,
          "brier": 0.0822979587,
          "precision_at_20pct": 0.19296875,
          "lift_at_20pct": 2.2834635417
        },
        {
          "model": "xgboost",
          "average_precision": 0.1398773599,
          "roc_auc": 0.5977959797,
          "brier": 0.0838334933,
          "precision_at_20pct": 0.1103940217,
          "lift_at_20pct": 1.3063292572
        },
        {
          "model": "pytorch_mlp",
          "average_precision": 0.1783610071,
          "roc_auc": 0.6764878126,
          "brier": 0.0808457658,
          "precision_at_20pct": 0.17578125,
          "lift_at_20pct": 2.080078125
        }
      ],
      "limitations": "Observed release record linkage; unknown actual disposition. True conversion remains deferred.",
      "explanations": [
        {
          "id": "olist_observed_win_xgboost",
          "model": "xgboost",
          "method": "Exact native TreeSHAP, raw log-odds",
          "scope": "All original held-out observations",
          "rows": 1278,
          "max_additivity_error": 1.91305298358202e-06,
          "global": {
            "path": "analysis/results/v2/model-lab/olist_observed_win_xgboost_global.csv",
            "sha256": "34f1382d49c2fad387c9d016e53641b3b08475c0b9ed0514b4c6ee91cebf3a1f"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/olist_observed_win_xgboost_global.png",
            "sha256": "6eb322fdfdd9e201c50971be90d66660fcb1f5192caa3139115bd2df17e7810f"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        },
        {
          "id": "olist_observed_win_logistic",
          "model": "logistic",
          "method": "Exact interventional linear SHAP, training-mean baseline, log-odds",
          "scope": "All original held-out observations",
          "rows": 1278,
          "max_additivity_error": 1.7763568394002505e-15,
          "global": {
            "path": "analysis/results/v2/model-lab/olist_observed_win_logistic_global.csv",
            "sha256": "38f0006e5e8693acf37757277fe5ba01b313c27969ff9b2a23c0aebc5a488c1a"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/olist_observed_win_logistic_global.png",
            "sha256": "4a0f5cc7925273c2775dcbf3c6b3eba391a60430f50cd798d0a0bc5041eb6b18"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        }
      ],
      "additional_artifacts": [
        {
          "model": "pytorch_mlp",
          "path": "data/processed/olist-research/observed_mlp.pt",
          "sha256": "a1baf7a7d4bf644b94d487b3ed367e1606f4852f660db4cf3ded6011752d7d4c",
          "local_only": true
        }
      ]
    },
    {
      "id": "bank_pre_contact",
      "version": "2.0-research-1",
      "title": "Bank campaign response",
      "source_id": "uci_bank_marketing",
      "contract_id": "campaign_response_pre_contact",
      "source_url": "https://archive.ics.uci.edu/dataset/222/bank+marketing",
      "license": "CC BY 4.0",
      "target": "Term deposit response",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "age",
        "job",
        "marital",
        "education",
        "default",
        "balance",
        "housing",
        "loan",
        "pdays",
        "previous",
        "poutcome"
      ],
      "input_fingerprints": {
        "full": "d1513ec63b385506f7cfce9f2c5caa9fe99e7ba4e8c3fa264b3aaf0f849ed32d"
      },
      "contract_sha256": "a3cd60604a57473560d22988583b7378eb433f3b8a677ef1066c5d234ffa2744",
      "split_policy": "chronological_60_20_20",
      "selected_model": "pytorch_mlp",
      "partition": {
        "train": {
          "rows": 27126,
          "positive": 1367,
          "prevalence": 0.05039445550394456
        },
        "validation": {
          "rows": 9042,
          "positive": 1066,
          "prevalence": 0.11789427117894272
        },
        "test": {
          "rows": 9043,
          "positive": 2856,
          "prevalence": 0.31582439455932765
        }
      },
      "artifact": {
        "path": "data/processed/uci-marketing-research/bank_pre_contact.joblib",
        "sha256": "867ccd3be46a463537fa74bf40658985384285e955ed8842fd84766d98b06ed6",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/uci-marketing-models/bank_pre_contact_test.csv",
        "sha256": "4d63ddad7ea76be34c448d66ddd26cb639a6450f8cd5a2ed8aa3efdff0f839d7"
      },
      "chart": {
        "path": "analysis/results/v2/uci-marketing-models/bank_pre_contact_curves.png",
        "sha256": "4db9f7f9a037c52df2ea531a93182b0b46a9a7f2ceefaaf54e4ad1ba40b170d6"
      },
      "metrics": [
        {
          "model": "prevalence",
          "threshold": 0.0503944555,
          "average_precision": 0.3158243946,
          "roc_auc": 0.5,
          "brier": 0.2865323989,
          "precision": 0.3158243946,
          "recall": 1.0,
          "f1": 0.4800403395,
          "precision_at_20pct": 0.3158243946,
          "lift_at_20pct": 1.0
        },
        {
          "model": "smoothed_rule",
          "threshold": 0.0504191929,
          "average_precision": 0.4677123424,
          "roc_auc": 0.645189448,
          "brier": 0.2770737769,
          "precision": 0.3490247837,
          "recall": 0.8333333333,
          "f1": 0.4919896641,
          "precision_at_20pct": 0.5757205903,
          "lift_at_20pct": 1.8229136198
        },
        {
          "model": "logistic",
          "threshold": 0.0578060783,
          "average_precision": 0.4531213996,
          "roc_auc": 0.6415991401,
          "brier": 0.2777967751,
          "precision": 0.4253994043,
          "recall": 0.550070028,
          "f1": 0.4797679035,
          "precision_at_20pct": 0.5002763958,
          "lift_at_20pct": 1.5840334199
        },
        {
          "model": "xgboost",
          "threshold": 0.053006947,
          "average_precision": 0.4038174433,
          "roc_auc": 0.6162680888,
          "brier": 0.2774404585,
          "precision": 0.3896872358,
          "recall": 0.6456582633,
          "f1": 0.4860305746,
          "precision_at_20pct": 0.458817026,
          "lift_at_20pct": 1.4527599321
        },
        {
          "model": "pytorch_mlp",
          "threshold": 0.0456144474,
          "average_precision": 0.4208949788,
          "roc_auc": 0.6230158259,
          "brier": 0.2874954939,
          "precision": 0.4094931617,
          "recall": 0.5346638655,
          "f1": 0.4637813212,
          "precision_at_20pct": 0.4494195688,
          "lift_at_20pct": 1.4230046081
        }
      ],
      "limitations": "Use publisher row order, fit on development only, preserve prior-contact sentinel and unknown categories; demographic/financial sensitivity required. Historical source-specific prediction; no operational use.",
      "explanations": [
        {
          "id": "bank_pre_contact_xgboost",
          "model": "xgboost",
          "method": "Exact native TreeSHAP, raw log-odds",
          "scope": "All original held-out observations",
          "rows": 9043,
          "max_additivity_error": 2.761094947345555e-06,
          "global": {
            "path": "analysis/results/v2/model-lab/bank_pre_contact_xgboost_global.csv",
            "sha256": "9a33a1eeff721d60b73707f5f90b769f7f57e63013da11399c0f1deb87d8ba6e"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/bank_pre_contact_xgboost_global.png",
            "sha256": "11f1840761dbf9d32eede41e4b8464e2da1b601e9282984417584a6ce747afaf"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        },
        {
          "id": "bank_pre_contact_pytorch_mlp",
          "model": "pytorch_mlp",
          "method": "Permutation-estimated grouped Shapley, log-odds",
          "scope": "64 seeded held-out observations; 20 permutations; six sampled training references; approximate",
          "rows": 64,
          "max_additivity_error": 2.384185791015625e-07,
          "global": {
            "path": "analysis/results/v2/model-lab/bank_pre_contact_pytorch_mlp_global.csv",
            "sha256": "73d4a85ac7d5d835860f677d945003b6ade2bef5f9456a6c6f14ec0d32111fd2"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/bank_pre_contact_pytorch_mlp_global.png",
            "sha256": "002bb2de35510bb61c348b25443a6b245de9c6561efee4ca56eb039ce9480c9c"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        }
      ]
    },
    {
      "id": "bank_history_only",
      "version": "2.0-research-1",
      "title": "Bank campaign history sensitivity",
      "source_id": "uci_bank_marketing",
      "contract_id": "campaign_response_pre_contact",
      "source_url": "https://archive.ics.uci.edu/dataset/222/bank+marketing",
      "license": "CC BY 4.0",
      "target": "Term deposit response",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "pdays",
        "previous",
        "poutcome"
      ],
      "input_fingerprints": {
        "full": "d1513ec63b385506f7cfce9f2c5caa9fe99e7ba4e8c3fa264b3aaf0f849ed32d"
      },
      "contract_sha256": "a3cd60604a57473560d22988583b7378eb433f3b8a677ef1066c5d234ffa2744",
      "split_policy": "chronological_60_20_20",
      "selected_model": "smoothed_rule",
      "partition": {
        "train": {
          "rows": 27126,
          "positive": 1367,
          "prevalence": 0.05039445550394456
        },
        "validation": {
          "rows": 9042,
          "positive": 1066,
          "prevalence": 0.11789427117894272
        },
        "test": {
          "rows": 9043,
          "positive": 2856,
          "prevalence": 0.31582439455932765
        }
      },
      "artifact": {
        "path": "data/processed/uci-marketing-research/bank_history_only.joblib",
        "sha256": "de7bafe124467834f211b17f3ac6288d299c112d4069d360500ff572d5ddbde1",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/uci-marketing-models/bank_history_only_test.csv",
        "sha256": "ad4ea1722fd48d5e73381fe9c8d5b60059360b95b1cf8cad7e7f38baa2dbe7ea"
      },
      "chart": {
        "path": "analysis/results/v2/uci-marketing-models/bank_history_only_curves.png",
        "sha256": "dc6a947cb1b9b7892fd5450ad861ca0d0d76f9f126c2b6a1e65900e3b6f58e88"
      },
      "metrics": [
        {
          "model": "prevalence",
          "threshold": 0.0503944555,
          "average_precision": 0.3158243946,
          "roc_auc": 0.5,
          "brier": 0.2865323989,
          "precision": 0.3158243946,
          "recall": 1.0,
          "f1": 0.4800403395,
          "precision_at_20pct": 0.3158243946,
          "lift_at_20pct": 1.0
        },
        {
          "model": "smoothed_rule",
          "threshold": 0.0504191929,
          "average_precision": 0.4677123424,
          "roc_auc": 0.645189448,
          "brier": 0.2770737769,
          "precision": 0.3490247837,
          "recall": 0.8333333333,
          "f1": 0.4919896641,
          "precision_at_20pct": 0.5757205903,
          "lift_at_20pct": 1.8229136198
        },
        {
          "model": "logistic",
          "threshold": 0.0501719452,
          "average_precision": 0.4100911049,
          "roc_auc": 0.6195247818,
          "brier": 0.2825814188,
          "precision": 0.3449416956,
          "recall": 0.7664565826,
          "f1": 0.4757661378,
          "precision_at_20pct": 0.5417751478,
          "lift_at_20pct": 1.7154316042
        },
        {
          "model": "xgboost",
          "threshold": 0.0504513606,
          "average_precision": 0.3493609727,
          "roc_auc": 0.5778934857,
          "brier": 0.2822004855,
          "precision": 0.3302540416,
          "recall": 0.8011204482,
          "f1": 0.4677023712,
          "precision_at_20pct": 0.449959797,
          "lift_at_20pct": 1.4247151415
        },
        {
          "model": "pytorch_mlp",
          "threshold": 0.0491041951,
          "average_precision": 0.3580635002,
          "roc_auc": 0.5488707969,
          "brier": 0.2881114185,
          "precision": 0.3116271243,
          "recall": 0.6484593838,
          "f1": 0.4209569269,
          "precision_at_20pct": 0.4139974326,
          "lift_at_20pct": 1.3108469129
        }
      ],
      "limitations": "Use publisher row order, fit on development only, preserve prior-contact sentinel and unknown categories; demographic/financial sensitivity required. Historical source-specific prediction; no operational use.",
      "explanations": [
        {
          "id": "bank_history_only_xgboost",
          "model": "xgboost",
          "method": "Exact native TreeSHAP, raw log-odds",
          "scope": "All original held-out observations",
          "rows": 9043,
          "max_additivity_error": 2.2111926227808e-06,
          "global": {
            "path": "analysis/results/v2/model-lab/bank_history_only_xgboost_global.csv",
            "sha256": "0dc823ad39ac1e6a34857d7db5eb66de54a4a3b1e2498916e23d4736131e8b04"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/bank_history_only_xgboost_global.png",
            "sha256": "b57b3f9da953f7a3700d9116c56e21bd52bbf9252bb3be773a18fe07d22d7099"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        },
        {
          "id": "bank_history_only_smoothed_rule",
          "model": "smoothed_rule",
          "method": "Exact single-feature interventional Shapley, probability",
          "scope": "All original held-out observations; reference is the mean training rule score",
          "rows": 9043,
          "max_additivity_error": 0.0,
          "global": {
            "path": "analysis/results/v2/model-lab/bank_history_only_smoothed_rule_global.csv",
            "sha256": "fdabd8b7259f8eea7bae4d9d3928fdac9cef78603c87093bd8bfa0f0f1ec85f6"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/bank_history_only_smoothed_rule_global.png",
            "sha256": "ca641e03142b7802c9f85f2336d26006dc80de7b299e2cb51e0e80ac226d4543"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        }
      ]
    },
    {
      "id": "shoppers_arrival",
      "version": "2.0-research-1",
      "title": "Shopper arrival conversion",
      "source_id": "uci_online_shoppers",
      "contract_id": "purchase_arrival_context",
      "source_url": "https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset",
      "license": "CC BY 4.0",
      "target": "Observed session purchase",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "SpecialDay",
        "Month",
        "OperatingSystems",
        "Browser",
        "Region",
        "TrafficType",
        "VisitorType",
        "Weekend"
      ],
      "input_fingerprints": {
        "sessions": "b3055ee355f59134d851d32641183cb4a8b45def7124d2f50442a042f358e0d9"
      },
      "contract_sha256": "3b5ecc6e9d5f5e55f7da045e4dde85ecbe526ffa1e5b7174a83d0cfbfa54282e",
      "split_policy": "stratified_signature_disjoint",
      "selected_model": "logistic",
      "partition": {
        "train": {
          "rows": 7397,
          "positive": 1144,
          "prevalence": 0.1546572934973638
        },
        "validation": {
          "rows": 2466,
          "positive": 382,
          "prevalence": 0.1549067315490673
        },
        "test": {
          "rows": 2467,
          "positive": 382,
          "prevalence": 0.154843940008107
        }
      },
      "artifact": {
        "path": "data/processed/uci-marketing-research/shoppers_arrival.joblib",
        "sha256": "d99e979a146f7295a0026e5e13467c41dcbf768fc6fc923d1d2ec43bfb3c62a3",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/uci-marketing-models/shoppers_arrival_test.csv",
        "sha256": "1e38301e84171857b6312d40ecac1c27bdd223190a0f1f4031b871ea74bd0927"
      },
      "chart": {
        "path": "analysis/results/v2/uci-marketing-models/shoppers_arrival_curves.png",
        "sha256": "d5ba32416b0bd5984004388aaaa767c8e592ddbffe5d014a453001b3b6d2b3a4"
      },
      "metrics": [
        {
          "model": "prevalence",
          "threshold": 0.1546572935,
          "average_precision": 0.15484394,
          "roc_auc": 0.5,
          "brier": 0.1308673291,
          "precision": 0.15484394,
          "recall": 1.0,
          "f1": 0.2681642682,
          "precision_at_20pct": 0.15484394,
          "lift_at_20pct": 1.0
        },
        {
          "model": "smoothed_rule",
          "threshold": 0.0951894388,
          "average_precision": 0.1755512644,
          "roc_auc": 0.54360679,
          "brier": 0.1295723452,
          "precision": 0.15484394,
          "recall": 1.0,
          "f1": 0.2681642682,
          "precision_at_20pct": 0.2142949231,
          "lift_at_20pct": 1.3839412966
        },
        {
          "model": "logistic",
          "threshold": 0.1705829501,
          "average_precision": 0.2762450213,
          "roc_auc": 0.6875776865,
          "brier": 0.1230422705,
          "precision": 0.2582938389,
          "recall": 0.5706806283,
          "f1": 0.3556280587,
          "precision_at_20pct": 0.3016194332,
          "lift_at_20pct": 1.9478930411
        },
        {
          "model": "xgboost",
          "threshold": 0.1784285605,
          "average_precision": 0.2692656949,
          "roc_auc": 0.699137444,
          "brier": 0.1227835938,
          "precision": 0.2765100671,
          "recall": 0.5392670157,
          "f1": 0.3655723159,
          "precision_at_20pct": 0.3068247542,
          "lift_at_20pct": 1.9815096037
        },
        {
          "model": "pytorch_mlp",
          "threshold": 0.2033568472,
          "average_precision": 0.2836552994,
          "roc_auc": 0.7010772534,
          "brier": 0.1220884472,
          "precision": 0.2762284197,
          "recall": 0.5445026178,
          "f1": 0.3665198238,
          "precision_at_20pct": 0.3076923077,
          "lift_at_20pct": 1.9871123641
        }
      ],
      "limitations": "Historical arrival-context benchmark conditional on field timing; no live claim. Historical source-specific prediction; no operational use.",
      "explanations": [
        {
          "id": "shoppers_arrival_xgboost",
          "model": "xgboost",
          "method": "Exact native TreeSHAP, raw log-odds",
          "scope": "All original held-out observations",
          "rows": 2467,
          "max_additivity_error": 1.7690163076622412e-06,
          "global": {
            "path": "analysis/results/v2/model-lab/shoppers_arrival_xgboost_global.csv",
            "sha256": "a374c354ec4e850b5bd397e006173730f8b158eadd12c28a2fac76fe92531ca9"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/shoppers_arrival_xgboost_global.png",
            "sha256": "dac625a9564f90aa3c1ed760f18294bbb8d247536e29978c0d09a51aebae685f"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        },
        {
          "id": "shoppers_arrival_logistic",
          "model": "logistic",
          "method": "Exact interventional linear SHAP, training-mean baseline, log-odds",
          "scope": "All original held-out observations",
          "rows": 2467,
          "max_additivity_error": 3.5762786865234375e-07,
          "global": {
            "path": "analysis/results/v2/model-lab/shoppers_arrival_logistic_global.csv",
            "sha256": "41d6142d63487c7ec43b7d741e765854a913080bcef847f543eb76c29a62fc83"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/shoppers_arrival_logistic_global.png",
            "sha256": "4499da4741aac5d19ae322cfe16499ec65ec48da38e6355b7ce08fcfdb61e615"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        }
      ]
    },
    {
      "id": "shoppers_session_summary",
      "version": "2.0-research-1",
      "title": "Shopper session summary",
      "source_id": "uci_online_shoppers",
      "contract_id": "purchase_session_summary",
      "source_url": "https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset",
      "license": "CC BY 4.0",
      "target": "Observed session purchase",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "Administrative",
        "Administrative_Duration",
        "Informational",
        "Informational_Duration",
        "ProductRelated",
        "ProductRelated_Duration",
        "SpecialDay",
        "Month",
        "OperatingSystems",
        "Browser",
        "Region",
        "TrafficType",
        "VisitorType",
        "Weekend"
      ],
      "input_fingerprints": {
        "sessions": "b3055ee355f59134d851d32641183cb4a8b45def7124d2f50442a042f358e0d9"
      },
      "contract_sha256": "e86aa8912896130b6c1e251dbe3eb9c17ec99a590247e60d50b9bf884d13e92c",
      "split_policy": "stratified_signature_disjoint",
      "selected_model": "xgboost",
      "partition": {
        "train": {
          "rows": 7398,
          "positive": 1145,
          "prevalence": 0.15477155988104893
        },
        "validation": {
          "rows": 2466,
          "positive": 381,
          "prevalence": 0.15450121654501217
        },
        "test": {
          "rows": 2466,
          "positive": 382,
          "prevalence": 0.1549067315490673
        }
      },
      "artifact": {
        "path": "data/processed/uci-marketing-research/shoppers_session_summary.joblib",
        "sha256": "804c1975890f606c05908b4afaa70904b2899fa880d05a0803a300ad209d8433",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/uci-marketing-models/shoppers_session_summary_test.csv",
        "sha256": "85e8ffda1136daf9f9607d70e6c113a539412558eaf2f4440aa68b2b29e01f38"
      },
      "chart": {
        "path": "analysis/results/v2/uci-marketing-models/shoppers_session_summary_curves.png",
        "sha256": "2326863d238fa553903d41d67c63b91ac3a866139447735626ddfe6f36a33756"
      },
      "metrics": [
        {
          "model": "prevalence",
          "threshold": 0.1547715599,
          "average_precision": 0.1549067315,
          "roc_auc": 0.5,
          "brier": 0.1309106543,
          "precision": 0.1549067315,
          "recall": 1.0,
          "f1": 0.268258427,
          "precision_at_20pct": 0.1549067315,
          "lift_at_20pct": 1.0
        },
        {
          "model": "smoothed_rule",
          "threshold": 0.1484622235,
          "average_precision": 0.168544364,
          "roc_auc": 0.5359080906,
          "brier": 0.1302732443,
          "precision": 0.2188365651,
          "recall": 0.2068062827,
          "f1": 0.2126514132,
          "precision_at_20pct": 0.198672911,
          "lift_at_20pct": 1.2825324571
        },
        {
          "model": "logistic",
          "threshold": 0.1623694599,
          "average_precision": 0.2775923063,
          "roc_auc": 0.7029423883,
          "brier": 0.1230020747,
          "precision": 0.2630410655,
          "recall": 0.6204188482,
          "f1": 0.3694466095,
          "precision_at_20pct": 0.2914979757,
          "lift_at_20pct": 1.8817644191
        },
        {
          "model": "xgboost",
          "threshold": 0.2014472783,
          "average_precision": 0.320165906,
          "roc_auc": 0.7446488328,
          "brier": 0.1182203442,
          "precision": 0.2944523471,
          "recall": 0.5418848168,
          "f1": 0.3815668203,
          "precision_at_20pct": 0.3279352227,
          "lift_at_20pct": 2.1169849715
        },
        {
          "model": "pytorch_mlp",
          "threshold": 0.1763287038,
          "average_precision": 0.3029770803,
          "roc_auc": 0.7324504326,
          "brier": 0.1200570911,
          "precision": 0.2810539523,
          "recall": 0.5863874346,
          "f1": 0.3799830365,
          "precision_at_20pct": 0.3137651822,
          "lift_at_20pct": 2.0255103122
        }
      ],
      "limitations": "Historical retrospective session-summary evaluation; no early-session claim. Historical source-specific prediction; no operational use.",
      "explanations": [
        {
          "id": "shoppers_session_summary_xgboost",
          "model": "xgboost",
          "method": "Exact native TreeSHAP, raw log-odds",
          "scope": "All original held-out observations",
          "rows": 2466,
          "max_additivity_error": 1.7760248738341033e-06,
          "global": {
            "path": "analysis/results/v2/model-lab/shoppers_session_summary_xgboost_global.csv",
            "sha256": "632d225fbd832d4449dbb84820f140803c0ab0a93a73221c51efeb93e6029b6e"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/shoppers_session_summary_xgboost_global.png",
            "sha256": "8eb7dc7bf19eff1c701500c26c8f110d6412b30d477d48af1c8f77c3875710b7"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        }
      ]
    },
    {
      "id": "iranian",
      "version": "2.0-research-1",
      "title": "Iranian telecom churn",
      "source_id": "uci_iranian_churn",
      "contract_id": "telecom_churn_9month",
      "source_url": "https://archive.ics.uci.edu/dataset/563/iranian+churn+dataset",
      "license": "CC BY 4.0",
      "target": "Month-12 telecom churn",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "Call  Failure",
        "Complains",
        "Subscription  Length",
        "Charge  Amount",
        "Seconds of Use",
        "Frequency of use",
        "Frequency of SMS",
        "Distinct Called Numbers",
        "Tariff Plan"
      ],
      "input_fingerprints": {
        "customers": "90d5fb6bd1630cd4de4b4d28fcf8b4cb92a8f6ab7484605b0799d47386f7dbe1"
      },
      "contract_sha256": "5233eb09f1d43bea395e9dde02d6d67db0219edcf2f1383fed340c3a3649a218",
      "split_policy": "stratified_signature_disjoint",
      "selected_model": "random_forest",
      "partition": {
        "train": {
          "rows": 1884,
          "churn": 295
        },
        "validation": {
          "rows": 631,
          "churn": 99
        },
        "test": {
          "rows": 635,
          "churn": 101
        }
      },
      "artifact": {
        "path": "data/processed/churn-research/iranian_churn.joblib",
        "sha256": "597c571e22c9cb2bb488272ad1bf53ab0c115d487212e5331ebfd9766cd39ca2",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/churn-models/iranian_test.csv",
        "sha256": "4ea17ea9066f91cd9795e6cb34a833803fc8226d646ba0377b25019d5211f0c1"
      },
      "chart": {
        "path": "analysis/results/v2/churn-models/iranian_curves.png",
        "sha256": "15ea703bff57368068402cf87fdd1fc52ea0ff42e845464d3ac2628d276d5793"
      },
      "metrics": [
        {
          "model": "prevalence",
          "threshold": 0.156581741,
          "average_precision": 0.1590551181,
          "roc_auc": 0.5,
          "brier": 0.1337627051,
          "precision": 0.1590551181,
          "recall": 1.0,
          "f1": 0.2744565217,
          "precision_at_20pct": 0.1590551181,
          "lift_at_20pct": 1.0,
          "log_loss": 0.438122786,
          "precision_at_10pct": 0.1590551181,
          "recall_at_10pct": 0.1007874016,
          "lift_at_10pct": 1.0,
          "expected_churn_in_top_10pct": 10.1795275591
        },
        {
          "model": "smoothed_rule",
          "threshold": 0.7415533014,
          "average_precision": 0.538756341,
          "roc_auc": 0.751807765,
          "brier": 0.0815684294,
          "precision": 0.8965517241,
          "recall": 0.5148514851,
          "f1": 0.6540880503,
          "precision_at_20pct": 0.455587549,
          "lift_at_20pct": 2.8643375603,
          "log_loss": 0.3030170146,
          "precision_at_10pct": 0.8204614385,
          "recall_at_10pct": 0.5198963571,
          "lift_at_10pct": 5.1583466676,
          "expected_churn_in_top_10pct": 52.5095320624
        },
        {
          "model": "logistic",
          "threshold": 0.3374692798,
          "average_precision": 0.8191144018,
          "roc_auc": 0.9519134498,
          "brier": 0.0594667085,
          "precision": 0.6557377049,
          "recall": 0.7920792079,
          "f1": 0.7174887892,
          "precision_at_20pct": 0.6377952756,
          "lift_at_20pct": 4.0099009901,
          "log_loss": 0.1964706033,
          "precision_at_10pct": 0.859375,
          "recall_at_10pct": 0.5445544554,
          "lift_at_10pct": 5.4030012376,
          "expected_churn_in_top_10pct": 55.0
        },
        {
          "model": "xgboost",
          "threshold": 0.3426700532,
          "average_precision": 0.8928007697,
          "roc_auc": 0.9740516186,
          "brier": 0.0467192605,
          "precision": 0.7317073171,
          "recall": 0.8910891089,
          "f1": 0.8035714286,
          "precision_at_20pct": 0.7086614173,
          "lift_at_20pct": 4.4554455446,
          "log_loss": 0.1611192524,
          "precision_at_10pct": 0.921875,
          "recall_at_10pct": 0.5841584158,
          "lift_at_10pct": 5.7959467822,
          "expected_churn_in_top_10pct": 59.0
        },
        {
          "model": "pytorch_mlp",
          "threshold": 0.3728840351,
          "average_precision": 0.7936296191,
          "roc_auc": 0.9505784848,
          "brier": 0.0624490641,
          "precision": 0.7362637363,
          "recall": 0.6633663366,
          "f1": 0.6979166667,
          "precision_at_20pct": 0.6535433071,
          "lift_at_20pct": 4.1089108911,
          "log_loss": 0.2077822983,
          "precision_at_10pct": 0.890625,
          "recall_at_10pct": 0.5643564356,
          "lift_at_10pct": 5.5994740099,
          "expected_churn_in_top_10pct": 57.0
        },
        {
          "model": "random_forest",
          "threshold": 0.2637097594,
          "average_precision": 0.8994391787,
          "roc_auc": 0.973884748,
          "brier": 0.0450533122,
          "precision": 0.7196969697,
          "recall": 0.9405940594,
          "f1": 0.8154506438,
          "precision_at_20pct": 0.7322834646,
          "lift_at_20pct": 4.603960396,
          "log_loss": 0.1602164207,
          "precision_at_10pct": 0.9375,
          "recall_at_10pct": 0.5940594059,
          "lift_at_10pct": 5.8941831683,
          "expected_churn_in_top_10pct": 60.0
        }
      ],
      "limitations": "Use publisher first-nine-month features and month-12 endpoint; handle charge code 10 and call-count anomalies without rewriting raw data. Historical source-specific prediction; no operational use.",
      "explanations": [
        {
          "id": "iranian_xgboost",
          "model": "xgboost",
          "method": "Exact native TreeSHAP, raw log-odds",
          "scope": "All original held-out observations",
          "rows": 635,
          "max_additivity_error": 3.7796562537550926e-06,
          "global": {
            "path": "analysis/results/v2/model-lab/iranian_xgboost_global.csv",
            "sha256": "c83c12e0fc58f37de74ad72f889cdda2737cdbca59b0fb08c08f4f3ffc74d71d"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/iranian_xgboost_global.png",
            "sha256": "6f15571f415239086586d79c53d3feb46e60ba59edbe2e76f5ef5ef29434b85d"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        },
        {
          "id": "iranian_random_forest",
          "model": "random_forest",
          "method": "Permutation-estimated grouped Shapley, probability",
          "scope": "64 seeded held-out observations; 20 permutations; six sampled training references; approximate",
          "rows": 64,
          "max_additivity_error": 4.440892098500626e-16,
          "global": {
            "path": "analysis/results/v2/model-lab/iranian_random_forest_global.csv",
            "sha256": "a2925c78b1745f34a03e79122eb1ef5470017be56f6f7e5810edfdbee4c99ab0"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/iranian_random_forest_global.png",
            "sha256": "f21b0e2c779096723fb8673c5e71f58e37104d668371819e4b78a31ecec30b27"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        }
      ]
    },
    {
      "id": "kkbox",
      "version": "2.0-research-1",
      "title": "KKBox subscription churn",
      "source_id": "kkbox",
      "contract_id": "subscription_churn",
      "source_url": "https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge",
      "license": "Subject to Competition Rules; research and education after acceptance; restricted redistribution",
      "target": "Subscription churn",
      "status": "blocked",
      "mode": "private research benchmark",
      "operational": false,
      "features": [],
      "input_fingerprints": {},
      "contract_sha256": null,
      "split_policy": null,
      "selected_model": null,
      "partition": {
        "status": "conditional"
      },
      "artifact": null,
      "evaluation": {
        "path": "analysis/results/v2/churn-models/kkbox_eligibility.csv",
        "sha256": "497850a7744af27792d65ea0636c9f5f873516dfc135f291e2a343d668cbaae9"
      },
      "chart": {
        "path": "analysis/results/v2/churn-models/kkbox_readiness.png",
        "sha256": "f6683dcaceeee50b71ee480be4dcd66a2637a558a88858e3d114b8be1e24e67c"
      },
      "metrics": [
        {
          "cohort": "train",
          "cutoff": "20170131",
          "labeled_records": 992931,
          "churn": 63471,
          "churn_rate": 0.06392287077349786,
          "candidate_matches": 856464,
          "candidate_coverage": 0.8625614468679093
        },
        {
          "cohort": "train_v2",
          "cutoff": "20170228",
          "labeled_records": 970960,
          "churn": 87330,
          "churn_rate": 0.08994191315811156,
          "candidate_matches": 835415,
          "candidate_coverage": 0.8604010463870808
        }
      ],
      "limitations": "Training contract subscription_churn denied: Resolve cohort mapping, feature cutoff and duration quality before model fitting; restricted academic use only.",
      "explanations": []
    },
    {
      "id": "cfpb",
      "version": "2.0-research-1",
      "title": "CFPB complaint intent",
      "source_id": "cfpb_complaint_text",
      "contract_id": "credit_card_issue_text",
      "source_url": "https://smltar.com/appendixdata",
      "license": "CFPB published public data available for analysis; textbook archival extract; privacy and release review required",
      "target": "Source-native message label",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "normalized_message"
      ],
      "input_fingerprints": {
        "complaints": "f4a5e174d364f1e1a25fac324e1a8224ff4e9454326e6e58abaa194bca93097b"
      },
      "contract_sha256": "024b7412179b96786dd93bf4dd709c853cbb3c085aa6d2a4dda8208db32941b1",
      "split_policy": "Only published credit card or prepaid card complaints with consent; chronological train through June 2019, validation July-August, test September onward; remove cross-partition normalized text duplicates; support >=50 training rows. No operational claims.",
      "selected_model": "tfidf_logistic",
      "partition": {
        "train": 5943,
        "validation": 2140,
        "test": 3342
      },
      "artifact": {
        "path": "data/processed/message-intent/cfpb_models.joblib",
        "sha256": "2d0bf69696194abf4113c61fa33dc89bec7285027c5844820b16771b5b81da35",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/message-intent/cfpb_test.csv",
        "sha256": "66e0387f6f605bfa2bc78b043671c2f8d0e5f723fb8be73108a0826cc3403287"
      },
      "chart": {
        "path": "analysis/results/v2/message-intent/cfpb_model_comparison.png",
        "sha256": "23d39e95b0c97c7a16ab929255b98df33e7bdeceab210c60ce2d223f30ac98d4"
      },
      "metrics": [
        {
          "model": "majority",
          "accuracy": 0.2315978456,
          "macro_f1": 0.0250728863,
          "weighted_f1": 0.0871023967,
          "top3_accuracy": 0.4685816876,
          "log_loss": 2.4224709332
        },
        {
          "model": "complement_nb",
          "accuracy": 0.5427887493,
          "macro_f1": 0.3216241059,
          "weighted_f1": 0.4867260655,
          "top3_accuracy": 0.8081986834,
          "log_loss": 2.2344164864
        },
        {
          "model": "tfidf_logistic",
          "accuracy": 0.5894673848,
          "macro_f1": 0.4581040251,
          "weighted_f1": 0.5747807675,
          "top3_accuracy": 0.855176541,
          "log_loss": 1.397695899
        },
        {
          "model": "pytorch_mlp",
          "accuracy": 0.5383004189,
          "macro_f1": 0.4490818643,
          "weighted_f1": 0.5417591909,
          "top3_accuracy": 0.8174745661,
          "log_loss": 1.4407014847
        }
      ],
      "limitations": "Historical text labels; no SaaS buying-intent or consent inference. Token identifiers in committed evidence are opaque.",
      "explanations": [
        {
          "id": "cfpb_tfidf_logistic",
          "model": "tfidf_logistic",
          "method": "Exact interventional linear SHAP; predicted-class raw score",
          "scope": "128 seeded held-out observations; class-specific linear scores",
          "rows": 128,
          "max_additivity_error": 1.430511474609375e-06,
          "global": {
            "path": "analysis/results/v2/model-lab/cfpb_tfidf_logistic_global.csv",
            "sha256": "57601fd35728cdc6cc882ce0ccd96cc8fb807ad7eb2bfe10aa5b4c4a50cd7363"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/cfpb_tfidf_logistic_global.png",
            "sha256": "6b08021b19f0bf58c9b24523b63404e32ca5aa0f5fb2c7444b2b51cfd5f2e650"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        }
      ]
    },
    {
      "id": "sms",
      "version": "2.0-research-1",
      "title": "SMS message screening",
      "source_id": "uci_sms_spam",
      "contract_id": "sms_spam_text",
      "source_url": "https://archive.ics.uci.edu/dataset/228/sms+spam+collection",
      "license": "CC BY 4.0; original corpus copyright and accompanying as-is notice",
      "target": "Source-native message label",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "normalized_message"
      ],
      "input_fingerprints": {
        "archive": "1587ea43e58e82b14ff1f5425c88e17f8496bfcdb67a583dbff9eefaf9963ce3"
      },
      "contract_sha256": "103cd990a2f4b848224967c90093969907db104f9732fd10a53d91ada0f185b4",
      "split_policy": "Read original labels, verified ZIP integrity, signature-disjoint stratified partition; no operational claims.",
      "selected_model": "tfidf_logistic",
      "partition": {
        "train": 3344,
        "validation": 1114,
        "test": 1114
      },
      "artifact": {
        "path": "data/processed/message-intent/sms_models.joblib",
        "sha256": "d58ca7c0f5097ec5975b6d8711d56fb888f9182f83a62801108bd4f851ccf94e",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/message-intent/sms_test.csv",
        "sha256": "eb15a7cb2291c1dd43f0f20858ba52eae2aa2f6312a5205c2e59c1822ad34e1a"
      },
      "chart": {
        "path": "analysis/results/v2/message-intent/sms_model_comparison.png",
        "sha256": "df81734a9930da8eda739239689d17de0c651254a68d2465085dfd3c8819d204"
      },
      "metrics": [
        {
          "model": "majority",
          "accuracy": 0.8662477558,
          "macro_f1": 0.4641654642,
          "weighted_f1": 0.8041645833,
          "top3_accuracy": 1.0,
          "log_loss": 0.3934589826
        },
        {
          "model": "complement_nb",
          "accuracy": 0.9775583483,
          "macro_f1": 0.9525161334,
          "weighted_f1": 0.97777503,
          "top3_accuracy": 1.0,
          "log_loss": 0.0983134704
        },
        {
          "model": "tfidf_logistic",
          "accuracy": 0.986535009,
          "macro_f1": 0.9710283631,
          "weighted_f1": 0.9865540355,
          "top3_accuracy": 1.0,
          "log_loss": 0.078505747
        },
        {
          "model": "pytorch_mlp",
          "accuracy": 0.973070018,
          "macro_f1": 0.9440942669,
          "weighted_f1": 0.9735758291,
          "top3_accuracy": 1.0,
          "log_loss": 0.1014417931
        }
      ],
      "limitations": "Historical text labels; no SaaS buying-intent or consent inference. Token identifiers in committed evidence are opaque.",
      "explanations": [
        {
          "id": "sms_tfidf_logistic",
          "model": "tfidf_logistic",
          "method": "Exact interventional linear SHAP; predicted-class raw score",
          "scope": "128 seeded held-out observations; class-specific linear scores",
          "rows": 128,
          "max_additivity_error": 7.224312188469639e-07,
          "global": {
            "path": "analysis/results/v2/model-lab/sms_tfidf_logistic_global.csv",
            "sha256": "8977ac7a4b19476e11849a9dff27c6c51d5c9ed73629d16945f03b1e4e97bdcf"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/sms_tfidf_logistic_global.png",
            "sha256": "eb382a674162577b9f2182e669532f5df433357954047f9139c655a5d25782e1"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        }
      ]
    },
    {
      "id": "olist_forecast",
      "version": "2.0-research-1",
      "title": "Olist merchandise forecast",
      "source_id": "olist_ecommerce",
      "contract_id": "merchandise_forecasting",
      "source_url": "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
      "license": "CC BY-NC-SA 4.0",
      "target": "Daily merchandise value",
      "status": "evaluated",
      "mode": "private research benchmark",
      "operational": false,
      "features": [
        "lag_1",
        "lag_7",
        "lag_14",
        "lag_28",
        "mean_7",
        "mean_28",
        "weekday_sin",
        "weekday_cos",
        "time_index"
      ],
      "input_fingerprints": {
        "items": "0bc4d068c4fe38cbb01bd90e8746e3c613fe7b4baef75fab7b0e329701c3e279",
        "orders": "8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf"
      },
      "contract_sha256": "074c0ad009b5c2e1c90f2b8093d0ea8e85cc72155233af4d4b4d4b439adaff0a",
      "split_policy": "rolling_origin_7day_nonoverlapping_12_development_12_test",
      "selected_model": "holt_winters",
      "partition": {
        "development_origins": 12,
        "test_origins": 12,
        "horizon_days": 7
      },
      "artifact": {
        "path": "data/processed/olist-forecasting/forecast_models.joblib",
        "sha256": "54d31fca31d695667ba30f5eede7ae4a5434bcf54b7702f837f7867d95d1e78a",
        "local_only": true
      },
      "evaluation": {
        "path": "analysis/results/v2/olist-forecasting/forecast_metrics.csv",
        "sha256": "8b1c6b22aeb5e3d9206937e396e7708ba55686a60a48afb976e87098cb15503e"
      },
      "chart": {
        "path": "analysis/results/v2/olist-forecasting/weekly_forecast.png",
        "sha256": "8c7965a34e208219c8a73d7d4364b6d62883384ab068b866b424579645d4f951"
      },
      "metrics": [
        {
          "period": "test",
          "model": "seasonal_naive",
          "grain": "weekly",
          "n": 12,
          "mae": 31593.638333333336,
          "rmse": 43511.00633004348,
          "wape": 0.1505220657691543,
          "bias_pct": 0.022379475518722807,
          "interval_coverage": 0.8333333333333334
        },
        {
          "period": "test",
          "model": "holt_winters",
          "grain": "weekly",
          "n": 12,
          "mae": 22034.190900064237,
          "rmse": 35135.4734937651,
          "wape": 0.10497784069175436,
          "bias_pct": 0.027446102553783595,
          "interval_coverage": 0.9166666666666666
        },
        {
          "period": "test",
          "model": "xgboost",
          "grain": "weekly",
          "n": 12,
          "mae": 23913.408333333336,
          "rmse": 35372.68929082117,
          "wape": 0.11393102573175126,
          "bias_pct": -0.002996462671805223,
          "interval_coverage": 0.9166666666666666
        },
        {
          "period": "test",
          "model": "pytorch_mlp",
          "grain": "weekly",
          "n": 12,
          "mae": 35074.74040039062,
          "rmse": 44745.869710359235,
          "wape": 0.16710713485041617,
          "bias_pct": 0.08815764915109521,
          "interval_coverage": 0.9166666666666666
        }
      ],
      "limitations": "Holt-Winters selected; evaluated rolling forecasts and interval coverage are shown. XGBoost is explained on the unscored final-origin forecast. Merchandise is not accounting revenue.",
      "explanations": [
        {
          "id": "olist_forecast_xgboost",
          "model": "xgboost",
          "method": "Exact native TreeSHAP, merchandise-value units",
          "scope": "Seven unscored, recursive final-origin forecast steps; no historical test-performance claim",
          "rows": 7,
          "max_additivity_error": 0.0105438232421875,
          "global": {
            "path": "analysis/results/v2/model-lab/olist_forecast_xgboost_global.csv",
            "sha256": "fe7751f7ac3a141eabf367eb9c1c8d631af50b1e833d5cedc5d7b54a14232082"
          },
          "chart": {
            "path": "analysis/results/v2/model-lab/olist_forecast_xgboost_global.png",
            "sha256": "d33ccd9bbdc80d241de11f9950fe0b1edff688c2cd0233bb7fc3bde676fadbed"
          },
          "individual": "Local-only anonymized contributions; no source rows or identities in GitHub"
        }
      ]
    }
  ]
};
