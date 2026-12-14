"""Build the static, aggregate-only dashboard report from the repository dataset."""

import hashlib
import json
import logging
import platform
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile

from .data import DATASET, FEATURES, ROOT, cohort_counts, load_data
from .modeling import evaluate

OUTPUT = ROOT / "web" / "report.json"
LOGGER = logging.getLogger(__name__)


def build(source: Path = DATASET, output: Path = OUTPUT) -> None:
    """Replace the last good report only after validation, evaluation and serialization."""
    LOGGER.info("Validating data and grouping counts")
    frame = load_data(source)
    groups = cohort_counts(frame)
    LOGGER.info("Evaluating four pipelines on %s records", len(frame))
    report = {
        "schema": 1,
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "versions": {
            "python": platform.python_version(),
            **{name: version(name) for name in ("numpy", "pandas", "scikit-learn", "scipy")},
        },
        "features": FEATURES,
        "cohorts": groups,
        "evaluation": evaluate(frame),
    }
    save_report(report, output)


def save_report(report: dict, output: Path) -> None:
    """Write valid JSON atomically to keep an interrupted build from breaking the site."""
    payload = json.dumps(report, allow_nan=False, indent=2) + "\n"
    with NamedTemporaryFile(dir=output.parent, mode="w", encoding="utf-8", delete=False) as tmp:
        tmp.write(payload)
    Path(tmp.name).replace(output)
    LOGGER.info("Wrote %s", output.name)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        build()
    except (OSError, ValueError) as exc:
        LOGGER.error("Build failed: %s", exc)
        raise SystemExit(1) from exc
