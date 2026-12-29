#!/bin/bash
# bash start.sh          open the app (the first time, it also downloads the data and trains the models)
# bash start.sh --test   run the tests
# bash start.sh --checks compare with simple rules, and leave out age and gender (about 10 minutes)
# bash start.sh --redo   train and test everything again from the start
set -e
cd "$(dirname "$0")"

PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v $c >/dev/null && $c -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then PY=$c; break; fi
done
[ -z "$PY" ] && { echo "Python 3.10 or newer is needed. Get it from python.org/downloads, then run this again."; exit 1; }
[ -d .venv ] || $PY -m venv .venv
. .venv/bin/activate
if [ ! -f .venv/ready ] || [ requirements.txt -nt .venv/ready ]; then
  echo "Installing what the project needs..."
  pip install -q --disable-pip-version-check -r requirements.txt
  if ! python -c "import lightgbm" 2>/dev/null; then
    echo "LightGBM needs one more library on a Mac. Run: brew install libomp"
    echo "Then run this script again."
    exit 1
  fi
  touch .venv/ready
fi

mkdir -p data reports
[ "$1" = "--redo" ] && rm -rf data/models data/customers.parquet data/scores*.parquet data/final_customers.parquet data/app.parquet reports/second_test.json
# Training happens once. Each step runs only if its result is missing, and the steps after it then run again too.
if [ ! -f data/customers.parquet ]; then
  rm -f data/scores_stage2.parquet
  echo "Building the customer table (downloads about 620 MB the first time)"; python -m targeting.build
fi
if [ ! -f data/scores_stage2.parquet ]; then
  rm -f data/scores.parquet
  echo "Checking the experiment"; python -m targeting.experiment > reports/experiment.txt
  echo "Training the first models (a few minutes)"; python -m targeting.stage2 > reports/stage2.txt
fi
if [ ! -f data/scores.parquet ]; then
  rm -f data/final_customers.parquet
  echo "Training the uplift tree, causal forest and neural network (several minutes)"; python -m targeting.stage3 | tee reports/stage3.txt
fi
if [ ! -f data/final_customers.parquet ]; then
  echo "Testing the decision (about a minute)"; python -m targeting.stage4 > reports/stage4.txt
fi
if [ ! -f data/final_customers.parquet ] || [ ! -f data/models/models.joblib ]; then
  rm -f data/app.parquet
  echo "Training the final models, testing them and saving them (a few minutes)"; python -m targeting.final_test | tee reports/final_test.txt
fi
[ -f data/app.parquet ] || python -m targeting.explain
if [ ! -f reports/second_test.json ]; then
  echo "Running the second experiment and the bandit (a few minutes, once)"; python -m targeting.second_test | tee reports/second_test.txt
fi

if [ "$1" = "--checks" ]; then python -m targeting.checks | tee reports/checks.txt; exit; fi
if [ "$1" = "--test" ]; then exec python -m pytest -q; fi
exec python -m targeting.app
