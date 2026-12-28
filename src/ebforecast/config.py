import os
from pathlib import Path

from .zones import ZONES

ROOT = Path(os.environ.get("EBF_ROOT", Path(__file__).resolve().parents[2]))
DATA = ROOT / "data"

# choose the zone with the EBF_ZONE environment variable
ZONE = os.environ.get("EBF_ZONE", "DE-LU")

SETTINGS = ZONES[ZONE]
TZ = SETTINGS["tz"]
RESULTS = ROOT / "results" / ZONE
TARGETS = ["price", "load", "wind", "solar"]
QUANTILES = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
QCOLS = [f"q{int(q * 100)}" for q in QUANTILES]

# Delivery days
VAL_START = "2026-01-01"
VAL_END = "2026-10-15"
TEST_START = "2026-10-17"
TEST_END = "2026-11-30"

# delivery day of the 15 November issue date, which has no actuals
NO_ACTUALS = ["2026-11-16"]
RETRAIN_DAYS = 28
