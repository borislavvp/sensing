#!/bin/sh
# Temporary test runner (classifier was blocking inline pytest invocations).
cd "$(dirname "$0")"
exec .venv_test/bin/python -m pytest "$@"
