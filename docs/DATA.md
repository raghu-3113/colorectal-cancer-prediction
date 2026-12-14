# Data provenance and interpretation

## Original status classification

The repository's [original file](https://github.com/raghu-3113/colorectal-cancer-prediction/blob/3ad25e49608c3826ea3e25ab50f2e9457e2373a9/dataset.csv) contains 89,945 rows and 30 columns. Its SHA-256 is `1fdefc2779517e5c9e7901b5a78b6b617db20a5df8875fd8a020eeffc0eb84fd` using LF line endings.

A [public copy](https://github.com/ginadev-dutra/app-previsao-cancer-colorretal/blob/7a6cc4442eeca3cb80134efcf20f6ae01a70aa18/data/colorectal_cancer_prediction.csv) has the same Git blob identifier (`bdbb4c8520072d68749e0e374fda45b446adf1d0`). Byte equality establishes that the contents match. It does not establish the original publisher, collection procedure, consent, synthetic origin or license.

The recorded status lacks a date or follow-up window. The file also assigns recurrence intervals to cases without recorded recurrence. It supports a demonstration of binary classification and evaluation. It cannot identify cancer incidence, provide a time-specific prognosis or support causal claims. Keep the original records out of the site. Verify permissions before sharing the CSV further.

## Historical longitudinal trial

The second study uses the [colon dataset from the R survival package](https://github.com/therneau/survival/blob/b76de62301f2ed4efcdbd8c062acc6759a54e511/man/colon.Rd). The package documentation relates this version to the historical adjuvant trial reported by Moertel and colleagues in 1995 ([PMID 7847642](https://pubmed.ncbi.nlm.nih.gov/7847642/)). The historical population and treatment context limit generalization to present-day care.

| Check | Value |
| --- | --- |
| Input | [Pinned Rdatasets CSV](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/cc03c29690889dbe83089f5206e2422db8c3f71f/csv/survival/colon.csv) |
| Git revision | `cc03c29690889dbe83089f5206e2422db8c3f71f` |
| SHA-256 | `6f3472a64f696e3195daa198f054180c3e4c66408f7fb8c548c6f4c7b8f898ee` |
| Structure | 1,858 records, 929 participants, one row per endpoint per participant |
| Death endpoint | `etype = 2`, 452 observed deaths, 477 right-censored at last follow-up |
| Three-year analysis | 928 known outcomes, 302 deaths by day 1,095, one participant censored earlier |

The [mirror's licensing note](https://github.com/vincentarelbundock/Rdatasets/blob/1dcc2bf5f955cc1224a3e1307256e1fe86b68dae/README.md#license) distinguishes its code license from the unresolved status of the underlying data. The repository distributes only summary statistics for the trial. The optional rebuild reads the pinned public file and refuses unexpected bytes. Retain the citations and verify rights before redistributing underlying records.

### Estimation

The Kaplan–Meier estimate uses all 929 death-endpoint rows. At each distinct death time, multiply the prior survival estimate by one minus the fraction of people at risk who died. A participant censored at that time is still counted in the denominator. The risk set shown in the dashboard is the number under observation immediately before a selected time.

Censoring contributes follow-up until last contact. Interpreting the estimate requires an independent censoring assumption. The curve samples the product-limit estimate every quarter for five 365-day years. The display joins these samples and shows pointwise 95% log-log Greenwood intervals. Treatment arms are pooled. This analysis does not compare treatment effects.

### Three-year classification

The positive label means death on or before day 1,095. A participant followed through day 1,095 without a recorded death by then has a negative label. One earlier loss to follow-up leaves the three-year outcome unknown. This participant stays in the survival curve and is excluded from the binary analysis. Excluding early censoring could introduce selection bias, especially in a cohort with more missing follow-up.

Predictors reflect baseline age, recorded sex, obstruction, perforation, adherence to nearby organs, surgery-to-registration timing, extent and differentiation. The source flags disagreement between `nodes` and `node4`. Both are excluded along with treatment, identifiers, event type, follow-up time and outcome fields.

Each of five stratified folds fits age scaling, most-frequent imputation for missing differentiation, categorical encoding and logistic regression on its training portion. The reference model uses that fold's training death fraction. The AUC is the mean of within-fold AUCs. The Brier scores use every eligible participant's held-out score. Calibration groups divide the ordered held-out scores into five similarly sized groups, with ties resolved in row order.

These are internal estimates. The cohorts have different endpoints and features, so their AUC values cannot be used to claim a performance improvement. An external evaluation would require independent data with the same endpoint, predictor definitions and prediction time.
