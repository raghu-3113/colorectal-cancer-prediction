# CRC Atlas · Colorectal cancer outcomes

[Open the interactive dashboard](https://raghu-3113.github.io/colorectal-cancer-prediction/)

CRC Atlas explores two separate questions. Can models distinguish recorded survival status in 89,945 cases? How does estimated survival change with follow-up in a historical trial of 929 participants?

**The original cohort illustrates why accuracy can mislead.** Predicting “Survived” for every test record gets 74.87% accuracy. The trained models achieve ROC AUC values of 0.502–0.506, close to chance. These results do not support individual predictions.

[Run locally](#run-the-dashboard) · [Original evaluation](#evaluation) · [Follow-up study](#follow-up-study) · [Data sources](docs/DATA.md) · [Notebook](cancer_prediction_model.ipynb) · [Demo and interview guide](docs/INTERVIEW.md)

![Cohort overview showing recorded status by region and stage distribution](docs/overview.png)

> **Educational use only.** Both cohorts contain diagnosed cases. Neither answers who will develop cancer. Only the historical trial includes follow-up time and censoring information. Neither model has external clinical validation.

## Run the dashboard

**For an interview or offline demo**, run `python -m crc.offline` from the project root, then open `dist/CRC-Atlas.html` in a browser. The file contains both aggregate reports, the charts, icons and all four views. It needs no server or network. External references still require internet access. Regenerate it after changing the reports or UI.

**For local development**, serve the static files over HTTP.

The repository includes both [cohort](web/report.json) and [trial](web/trial.json) reports. Use Python 3.12 from the repository root. No package installation, database or credentials are required.

```bash
python -m http.server 3000 --bind 127.0.0.1 --directory web
```

Open [localhost:3000](http://127.0.0.1:3000/) in a modern browser. The source files in the web folder use JavaScript modules and JSON requests, which need HTTP.

- **Overview** filters by region, stage and age decade. Compare counts with shares, focus a bar for exact values or switch the breakdown table between dimensions. Export CSV downloads the selected grouped counts.
- **Model lab** compares four fixed classifiers. Move the decision threshold to see which errors change. The held-out population stays fixed when you change the overview filters.
- **Follow-up** explores one-, three- and five-year survival, with pointwise confidence intervals and a separate three-year mortality model.
- **Methodology** lists the features, data limits, split, package versions and SHA-256 fingerprint of the input.

![Model comparison and interactive threshold explorer with a confusion matrix](docs/model-lab.png)

[View a filtered mobile cohort in dark mode](docs/mobile.png)

## Follow-up study

The historical stage C colon cancer trial has separate recurrence and death records. The analysis selects the death endpoint once per participant. All 929 participants contribute to Kaplan–Meier estimation, including 477 with right-censored follow-up.

| Time since trial baseline | Estimated survival | Pointwise 95% CI | At risk just before |
| --- | ---: | ---: | ---: |
| 1 year | 91.6% | 89.6–93.2% | 852 |
| 3 years | 67.5% | 64.3–70.4% | 626 |
| 5 years | 56.4% | 53.2–59.6% | 511 |

A separate logistic regression predicts **death by day 1,095**. Among 928 known outcomes, 302 deaths occurred by that day. One person was censored earlier and excluded from classification. The five-fold mean ROC AUC was **0.632 ± 0.029** (fold SD). The held-out Brier score was 0.2102 against 0.2195 for the training prior. These results describe internal validation on historical data. The outcome differs from the original file, so the two experiments cannot be ranked against each other.

![Follow-up view showing survival intervals and observed mortality by prediction group](docs/follow-up.png)

See [data sources and methods](docs/DATA.md) for the trial citation, processing details, licensing uncertainty and the limits of these estimates.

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
    R[Pinned trial file] --> D[One death endpoint per participant]
    D --> KM[Kaplan-Meier estimates]
    D --> L[Three-year classification]
    KM --> A[web/trial.json]
    L --> A
    A --> UI
```

Python, pandas and NumPy handle validation and aggregation. Scikit-learn handles preprocessing and evaluation. The notebook uses Matplotlib and imports the same Python functions as the report builder. The browser uses HTML, CSS, JavaScript and SVG. It only needs the published aggregate reports to filter the cohort and recompute confusion matrices.

| Path | Responsibility |
| --- | --- |
| [crc/data.py](crc/data.py) | Required fields, accepted values, feature list and grouping |
| [crc/modeling.py](crc/modeling.py) | Pipelines, stratification, evaluation and threshold counts |
| [crc/trial.py](crc/trial.py) | Verify trial input, estimate survival and evaluate three-year outcomes |
| [crc/build.py](crc/build.py) | Build metadata and replace the report after successful evaluation |
| [cancer_prediction_model.ipynb](cancer_prediction_model.ipynb) | Explore distributions, correlations, data quality and classification reports |
| [web/](web/) | Self-contained static site and generated report |
| [tests/](tests/) | Python regression tests and Playwright browser checks |
| [.github/workflows/checks.yml](.github/workflows/checks.yml) | Clean installation, validation, notebook execution and browser checks |

## Evaluation

This section uses the original status dataset only. The original CSV contains 30 columns. Of the 89,945 cases, 67,341 are labeled Survived and 22,604 Deceased. The loader checks the required columns, unique IDs, category values and dataset-specific numeric ranges. It rejects missing required values. Region is used only for exploration.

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

Every trained model's pointwise 95% DeLong interval for test AUC includes 0.5. For example, the gradient boosting interval runs from 0.496 to 0.516. These intervals describe test-sample uncertainty conditional on the fitted models. The constant prior has a fixed AUC of 0.5.

The class prior assigns every record the training fraction labeled Survived. Its recall for Deceased is zero at 0.50. Balanced accuracy gives both classes equal weight. ROC AUC measures ranking, and the Brier score measures squared error in the scores. Fold SD describes variability across splits. The [report](web/report.json) includes fold results and per-class precision, recall and F1.

With discrimination this close to chance, individual explanations or fine-tuning on this test set could promote noise. The useful application here is **model review**. A team can inspect the cohort, compare against a trivial rule and decide whether better data is needed before investing in a prediction service.

## Reproduce the analysis

Use Python 3.12 from the repository root. In a source-only ZIP, restore the original `dataset.csv` from your repository checkout before rebuilding the original analysis. The static site and trial rebuild work without that CSV.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m crc.build
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. The build replaces `web/report.json` after validation and evaluation succeed. The input hash, software versions and Git revision identify the experiment. Small numerical differences are possible across platforms.

To regenerate the follow-up report independently, run `python -m crc.trial --download`. The command reads a [pinned public CSV](docs/DATA.md) in memory and checks its SHA-256. For an offline rebuild, use `python -m crc.trial --file path/to/colon.csv`. Neither command publishes raw records.

To run the notebook in a Jupyter-compatible editor, install `python -m pip install -r requirements-notebook.txt` and select the virtual environment as the kernel. Run all cells from the repository root. Keep saved outputs clear of individual records.

## Test and contribute

```bash
python -m unittest discover -s tests -v
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python -m crc.offline
python tests/browser.py
```

Set `CRC_TRIAL_FILE` to a local copy of the pinned CSV to include the full trial rebuild test. Otherwise the suite skips that one optional integration check. CI stages the pinned file in its temporary directory.

The browser suite exercises the single-file export with networking disabled. It also starts its own loopback server and checks filtering, keyboard interaction, export contents, threshold calculations, mobile layout and invalid report handling. It can also use an existing Chromium executable via `CHROMIUM_PATH`.

For changes to the experiment, update the tests, regenerate the report and reconcile the table above. For UI changes, check both color themes and refresh affected screenshots from the running site. Keep patient-level examples, credentials, model pickles and notebook output out of pull requests.

## Deployment and data handling

Publish only the contents of **`web/`** to an HTTPS static host with `index.html` as its entry point. Keep relative paths intact and serve JavaScript, JSON and SVG with their normal MIME types. Verify `#overview`, `#models` and `#follow-up` under the site’s base path. The local Python server is for development.

For GitHub Pages, first verify publication rights for the summaries. Once the [manual Pages workflow](.github/workflows/pages.yml) is on the default branch, choose **Settings → Pages → GitHub Actions**. In **Actions → Publish CRC Atlas to GitHub Pages**, select the reviewed revision and run the workflow. It stages eight named static files and excludes the CSV, Git directory and notebook. A push alone does not deploy the site.

The site makes no external data requests, stores no individual predictions and requires no environment variables. The original cohort builder rejects cells with fewer than ten records in either outcome. This rule alone cannot establish anonymity. The original CSV remains in the public source repository. Its sequential identifiers are excluded from the site and the models.

## Limitations and next steps

- Confirm the dataset source, sampling process, reuse rights and whether the records are synthetic. None is documented in the repository.
- Obtain an independent, permissioned cohort with harmonized baseline fields and dates to validate the trial experiment.
- Validate on independent sites or periods and examine subgroup performance, calibration and uncertainty before considering operational use.

## Attribution and license

Original project by [Raghu (@raghu-3113)](https://github.com/raghu-3113). The original repository contains no explicit software license or dataset license. Confirm usage rights with the owner and data provider before redistribution.
