"""Validate the repository CSV and release only grouped counts for exploration."""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset.csv"
TARGET = "Survival_Status"
NUMERIC = ("Age", "BMI")
STAGES = ("I", "II", "III", "IV")
LEVELS = ("Low", "Medium", "High")
# Explicit inclusion prevents new CSV columns or later outcomes from entering training.
CATEGORIES = {
    "Stage_at_Diagnosis": STAGES,
    "Tumor_Aggressiveness": LEVELS,
    "Family_History": ("Yes", "No"),
    "Previous_Cancer_History": ("Yes", "No"),
    "Screening_Regularity": ("Regular", "Irregular", "Never"),
    "Diet_Type": ("Balanced", "Western", "Traditional"),
    "Physical_Activity_Level": LEVELS,
    "Smoking_Status": ("Never", "Former", "Current"),
    "Alcohol_Consumption": LEVELS,
    "Red_Meat_Consumption": LEVELS,
    "Fiber_Consumption": LEVELS,
    "Time_to_Diagnosis": ("Timely", "Delayed"),
}
FEATURES = [*NUMERIC, *CATEGORIES]
REGIONS = ("North America", "Europe", "Asia Pacific", "Latin America", "Africa")
REQUIRED = ["Patient_ID", *FEATURES, "Region", TARGET]


def load_data(path: Path = DATASET) -> pd.DataFrame:
    """Load only the required fields. Bounds describe this CSV, not clinical cutoffs."""
    frame = pd.read_csv(path, usecols=REQUIRED, encoding="utf-8")
    if frame.empty or frame.isna().any().any():
        raise ValueError("Required columns must contain complete records.")
    ids = frame.pop("Patient_ID")
    if not ids.is_unique:
        raise ValueError("Repeated patient IDs would risk train/test overlap.")
    for column, choices in {
        **CATEGORIES,
        "Region": REGIONS,
        TARGET: ("Survived", "Deceased"),
    }.items():
        if not frame[column].isin(choices).all():
            raise ValueError(f"Unexpected category in {column}.")
    for column, lower, upper in (("Age", 20, 89), ("BMI", 18.5, 40)):
        values = pd.to_numeric(frame[column], errors="coerce")
        if not values.between(lower, upper).all():
            raise ValueError(f"{column} must be between {lower} and {upper}.")
        frame[column] = values
    if (frame["Age"] % 1 != 0).any():
        raise ValueError("Age must be a whole number.")
    if frame[TARGET].nunique() != 2 or frame[TARGET].value_counts().min() < 10:
        raise ValueError("Both outcomes need at least ten records for stratification.")
    return frame


def cohort_counts(frame: pd.DataFrame) -> list[dict]:
    """Summarize age decades, stages and regions without releasing individual rows."""
    grouped = (
        frame.assign(age=(frame["Age"] // 10 * 10).astype(int))
        .groupby(["Region", "Stage_at_Diagnosis", "age", TARGET])
        .size()
        .unstack(fill_value=0)
        .rename(columns={"Deceased": "deceased", "Survived": "survived"})
        .reset_index()
        .rename(columns={"Region": "region", "Stage_at_Diagnosis": "stage"})
    )
    if np.any(grouped[["survived", "deceased"]].to_numpy() < 10):
        raise ValueError("Small outcome cell detected. Review grouping before publishing.")
    return grouped.to_dict(orient="records")
