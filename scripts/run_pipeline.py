#!/usr/bin/env python3
"""Run one collection and analysis cycle using sample feeds by default."""

from app.analysis.pipeline import run_pipeline

if __name__ == "__main__":
    result = run_pipeline(mode="offline")
    run = result["run"]
    print(
        f"Pipeline {run['status']}: "
        f"{run['signals_collected']} signals, "
        f"{run['briefs_created']} briefs, "
        f"{run['alerts_created']} alerts."
    )
