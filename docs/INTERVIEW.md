# How to present CRC Atlas

## A 90-second walkthrough

1. **Frame the question.** The CSV contains diagnosed cases. A risk model for developing cancer would need people without cancer as well. This project examines the binary label recorded in this file.
2. **Show the distribution.** Open Overview and point out that roughly three in four cases are labeled Survived. Choose Europe to see the age breakdown. Toggle Count and Share to separate the number of records from the outcome mix.
3. **Challenge the headline metric.** Open Model lab, choose Prior baseline and set the threshold to 0.50. The classifier gets 13,468 test records right while missing all 4,521 Deceased records. Ask which error an accuracy-only review would overlook.
4. **Change one decision.** Move the prior threshold from 0.74 to 0.75. Every prediction flips because the baseline gives everyone the same score. Choose Balanced logistic at 0.50 and compare the two recall values. Class weighting changes the decisions while the ranking stays near chance.
5. **Change the question.** In Follow-up, switch between one and five years. The original file cannot support those estimates. The separate colon trial has follow-up and a censoring indicator. Explain why 929 people contribute to the curve and only 928 to the three-year classifier.
6. **Close with the engineering decision.** Show the Methodology tab and [model code](../crc/modeling.py). The project ships an evaluation tool. An individual prognosis endpoint would have no demonstrated benefit here.

## Questions worth preparing for

### What did the original notebook get wrong?

It referred to a missing filename, transformed the entire dataset before the split and retained variables measured after the prediction point. Dropping the recurrence label still left its timing. Removing that one field alone would also leave treatment and follow-up information. The new loader accepts an explicit list of fields and uses the ID only to check uniqueness.

### How do you prevent leakage?

The outer split reserves the test set. Within the training partition, scikit-learn clones a pipeline per fold, learns scaling and one-hot categories on that fold’s training rows and applies the learned transform to its validation rows. The final pipeline refits on the full training partition. This controls preprocessing leakage. Only the data owner can verify whether every selected feature was truly known at diagnosis.

### Why compare these four approaches?

The class prior measures the value of knowing class frequency alone. Logistic regression checks for a linear signal in log odds. The balanced version preserves the original class-weighting idea. Shallow histogram gradient boosting tests for nonlinear patterns and interactions. Fixed settings limit the temptation to optimize chance differences.

### What do the scores mean?

At a threshold of 0.50, the prior baseline predicts Survived for every case. Its accuracy is 13,468 / 17,989, or 74.87%. Its balanced accuracy is the mean of 100% Survived recall and 0% Deceased recall, or 50%.

The boosted model’s test ROC AUC is about 0.506. A score near 0.5 means little capacity to rank the two classes. The Brier score averages squared differences between predicted scores and the binary label. Weighting changes the effective class prior, so a balanced model’s output needs calibration assessment before anyone interprets it as a probability.

### Would you ship this classifier or explain individual cases with SHAP?

No. The rankings are close to chance and the outcome window is unknown. Feature attributions can explain fluctuations learned from noise. A better next experiment starts with a documented cohort and a meaningful prediction time. Predefine metrics and thresholds on training and validation data, then use independent records for final evaluation.

### How does the browser update the confusion matrix?

Python sorts held-out scores within each true class. At thresholds from 0.00 through 1.00 it counts scores greater than or equal to each cutoff. Two 101-element arrays per model store true and false positives. Subtracting those values from the corresponding actual class totals gives false negatives and true negatives. Each slider change takes constant time. The browser never receives an individual score.

### Why a static site?

The data is fixed, and the UI only needs grouped counts and evaluation summaries. The model build can run separately from the site, the hosting surface is small, and there is no untrusted model deserialization or patient input. A changed dataset requires rebuilding and reviewing the report. A live inference service would introduce new authentication, privacy and monitoring requirements.

### Which tests would catch a regression?

[Python tests](../tests/test_pipeline.py) exercise malformed inputs, duplicate IDs, forbidden features, training-only statistics, small-cell rejection and threshold ties. The [browser suite](../tests/browser.py) checks the exported data, matrix counts, layout and report failure state. A source fingerprint ties the committed report to the checked-in CSV.

### How do you explain the second experiment?

The historical trial records recurrence and death separately. Restricting to the death endpoint avoids double-counting participants. Kaplan–Meier estimation uses each participant's time at risk. Someone lost to follow-up after one year still contributes that year. Their three-year outcome is unknown unless death was observed by then.

The three-year logistic model achieved a mean AUC of 0.632 in five stratified folds. The dashboard compares predicted and observed death fractions within five groups. The training prior scored 0.2195 in mean squared error versus 0.2102 for the model. The cohorts, time windows and positive labels differ, so comparing 0.632 to the original AUC as an improvement would be misleading.

### How much uncertainty is there?

The trial curve has pointwise Greenwood intervals. The original classifiers have DeLong intervals for ranking performance on the test set. Each trained classifier’s interval contains 0.5. Neither type of interval accounts for a new population, different treatments or all training variation.

### What remains unknown about the original data?

The original data source, sampling procedure, event times, follow-up, censoring and reuse rights are undocumented. Unique sequential IDs cannot establish that the data is anonymous, synthetic or representative. The descriptive percentages apply only to these records. Future work would require verified permissions, an explicit outcome definition and an external cohort.
