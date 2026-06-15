"""
Automation: daily data refresh + weekly model retraining.
Run via cron or Task Scheduler:
  Daily:  python ml/scripts/refresh_data.py --data-only
  Weekly: python ml/scripts/refresh_data.py --retrain
"""
import argparse
import os
import subprocess
import sys
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
SCRIPTS = os.path.join(BASE_DIR, "scripts")

def run(script, *args):
    cmd = [PY, os.path.join(SCRIPTS, script)] + list(args)
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=BASE_DIR)
    if result.returncode != 0:
        print(f"  ERROR: {script} exited with code {result.returncode}")
        sys.exit(result.returncode)
    print(f"  OK")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-only", action="store_true", help="Refresh data only, no retraining")
    parser.add_argument("--retrain", action="store_true", help="Full retrain pipeline")
    parser.add_argument("--max-matches", default="300", help="Max xG matches to fetch")
    args = parser.parse_args()

    print("=" * 60)
    print(f"Refresh pipeline — {datetime.now().isoformat()}")
    print("=" * 60)

    run("download_statsbomb.py", args.max_matches)
    run("feature_engineering.py")

    if args.retrain or not args.data_only:
        run("train_model.py")
        run("explain_model.py")
        print("\nRetrain complete. Restart ML service to load new model.")
    else:
        print("\nData refresh complete (no retraining).")


if __name__ == "__main__":
    main()
