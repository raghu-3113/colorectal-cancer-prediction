# CRC Atlas · Colorectal cancer survival status

Can information available around diagnosis distinguish cases labeled **Survived** from those labeled **Deceased**? This project explores 89,945 records, compares four classification strategies and makes the evaluation interactive.

**The main finding is a caution about accuracy.** Predicting “Survived” for every test record gets 74.87% accuracy. The trained models achieve ROC AUC values of 0.502–0.506, close to chance. These results do not support individual predictions.

[Run locally](#run-the-dashboard) · [Results](#evaluation) · [Notebook](cancer_prediction_model.ipynb) · [Demo and interview guide](docs/INTERVIEW.md)

![Cohort overview showing recorded status by region and stage distribution](docs/overview.png)

> **Educational use only.** All cases already have a diagnosis. The data cannot answer who will develop cancer. No defined follow-up window or censoring indicator is available, so these labels cannot estimate five-year survival or time to an event.

## Run the dashboard

The repository includes a generated [report](web/report.json). With Python 3.12, start a local server from the repository root. The dashboard needs no package installation, database or credentials.

```bash
python -m http.server 3000 --bind 127.0.0.1 --directory web
```

Open [localhost:3000](http://127.0.0.1:3000/) in a modern browser. Use HTTP because browsers restrict modules and JSON requests when opening files directly.

- **Overview** filters by region, stage and age decade. Compare counts with shares, focus a bar for exact values or switch the breakdown table between dimensions. Export CSV downloads the selected grouped counts.
- **Model lab** compares four fixed classifiers. Move the decision threshold to see which errors change. The held-out population stays fixed when you change the overview filters.
- **Methodology** lists the features, data limits, split, package versions and SHA-256 fingerprint of the input.

![Model comparison and interactive threshold explorer with a confusion matrix](docs/model-lab.png)

[View a filtered mobile cohort in dark mode](docs/mobile.png)

## How it works

```mermaid
flowchart LR
    CSV[dataset.csv] --> V[Schema and ID checks]
    V --> G[Group by region, stage and age]
    V --> F[14 selected features]
    F --> S[Stratified split]
    S --> T[Training set]
    T --> CV[Five-fold evaluation]
    T --> Fit[Refit each pipeline]
    S --> H[Reserved test set]
    Fit --> M[Test metrics and threshold counts]
    H --> M
    G --> J[web/report.json]
    CV --> J
    M --> J
    J --> UI[Static dashboard]
```

Python, pandas and NumPy handle validation and aggregation. Scikit-learn handles preprocessing and evaluation. The notebook uses Matplotlib and imports the same Python functions as the report builder. The browser uses HTML, CSS, JavaScript and SVG. It only needs the published aggregate report to filter the cohort and recompute confusion matrices.

| Path | Responsibility |
| --- | --- |
| [crc/data.py](crc/data.py) | Required fields, accepted values, feature list and grouping |
| [crc/modeling.py](crc/modeling.py) | Pipelines, stratification, evaluation and threshold counts |
| [crc/build.py](crc/build.py) | Build metadata and replace the report after successful evaluation |
| [cancer_prediction_model.ipynb](cancer_prediction_model.ipynb) | Explore distributions, correlations, data quality and classification reports |
| [web/](web/) | Self-contained static site and generated report |
| [tests/](tests/) | Python regression tests and Playwright browser checks |
| [.github/workflows/checks.yml](.github/workflows/checks.yml) | Clean installation, validation, notebook execution and browser checks |

## Evaluation

The original CSV contains 30 columns. Of the 89,945 cases, 67,341 are labeled Survived and 22,604 Deceased. The loader checks the required columns, unique IDs, category values and dataset-specific numeric ranges. It rejects missing required values. Region is used only for exploration.

The prediction point is diagnosis. The [feature list](crc/data.py) includes age, BMI, disease stage, tumor aggressiveness, history, lifestyle, screening and diagnostic timing. We assume these were available by diagnosis. The source does not document their timestamps. Treatment, follow-up, recurrence and identifiers are excluded. Even records labeled as having no recurrence have a value for `Time_to_Recurrence`.

1. Reserve 17,989 test records using stratification and seed 42. Keep 71,956 records for training.
2. Compare four fixed strategies with five stratified folds of the training set. Each pipeline learns numeric scaling and category encoding inside each fold.
3. Refit each candidate on the training set and evaluate on the same held-out records. Survived is the positive class. A score of at least 0.50 predicts Survived.
4. Save aggregate results at 101 thresholds. The slider explores the test results for teaching. Choosing an operating threshold would require separate validation data.

| Classifier | Training CV AUC ± SD | Test AUC | Accuracy | Balanced accuracy | Brier score ↓ |
| --- | ---: | ---: | ---: | ---: | ---: |
| Class prior | 0.5000 ± 0.0000 | 0.5000 | 74.87% | 50.00% | 0.1882 |
| Logistic regression | 0.4961 ± 0.0035 | 0.5018 | 74.87% | 50.00% | 0.1882 |
| Class-balanced logistic | 0.4963 ± 0.0036 | 0.5020 | 49.29% | 49.87% | 0.2501 |
| Gradient boosting | 0.5018 ± 0.0035 | 0.5059 | 74.86% | 50.00% | 0.1882 |

The class prior assigns every record the training fraction labeled Survived. Its recall for Deceased is zero at 0.50. Balanced accuracy gives both classes equal weight. ROC AUC measures ranking, and the Brier score measures squared error in the scores. Fold SD describes variability across splits. The [report](web/report.json) includes fold results and per-class precision, recall and F1.

With discrimination this close to chance, individual explanations or fine-tuning on this test set could promote noise. The useful application here is **model review**. A team can inspect the cohort, compare against a trivial rule and decide whether better data is needed before investing in a prediction service.

## Reproduce the analysis

Use Python 3.12 from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m crc.build
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. The build replaces `web/report.json` after validation and evaluation succeed. The input hash, software versions and Git revision identify the experiment. Small numerical differences are possible across platforms.

To run the notebook in a Jupyter-compatible editor, install `python -m pip install -r requirements-notebook.txt` and select the virtual environment as the kernel. Run all cells from the repository root. Keep saved outputs clear of individual records.

## Test and contribute

```bash
python -m unittest discover -s tests -v
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python tests/browser.py
```

The browser suite starts its own loopback server and checks filtering, keyboard interaction, export contents, threshold calculations, mobile layout and invalid report handling. It can also use an existing Chromium executable via `CHROMIUM_PATH`.

For changes to the experiment, update the tests, regenerate the report and reconcile the table above. For UI changes, check both color themes and refresh affected screenshots from the running site. Keep patient-level examples, credentials, model pickles and notebook output out of pull requests.

## Deployment and data handling

Publish only the contents of **`web/`** to an HTTPS static host with `index.html` as its entry point. Keep relative paths intact and serve JavaScript, JSON and SVG with their normal MIME types. Verify `/#overview` and `/#models` under the site's base path. The local Python server is for development.

The site makes no external data requests, stores no individual predictions and requires no environment variables. The builder rejects cohort cells with fewer than ten records in either outcome. This rule alone cannot establish anonymity. The original CSV remains in the public source repository. Its sequential identifiers are excluded from the site and the models.

## Limitations and next steps

- Confirm the dataset source, sampling process, reuse rights and whether the records are synthetic. None is documented in the repository.
- Obtain a permissioned cohort with a defined index date, event dates and follow-up information before attempting time-to-event analysis.
- Validate on independent sites or periods and examine subgroup performance, calibration and uncertainty before considering operational use.

## Attribution and license

Original project by [Raghu (@raghu-3113)](https://github.com/raghu-3113). The repository contains no explicit software license or dataset license. Confirm usage rights with the owner and data provider before redistribution.
