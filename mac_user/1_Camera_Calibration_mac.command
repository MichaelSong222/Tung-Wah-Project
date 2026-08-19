#!/bin/bash
set -u
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_NAME="typing_capture"
POPUP_FLAG="$PROJECT_ROOT/.typing_capture_first_launch_notice"

echo "Initializing Tung Wah Typing Capture..."
echo "The first launch may take 5-15 minutes depending on internet speed."
echo "Please do not close this window."
echo ""

if [ ! -f "$POPUP_FLAG" ]; then
  osascript -e 'display dialog "Initializing Tung Wah Typing Capture.\nThe first launch may take 5-15 minutes depending on internet speed.\nPlease do not close the terminal window." buttons {"OK"} default button "OK"' >/dev/null 2>&1 || true
  touch "$POPUP_FLAG" >/dev/null 2>&1 || true
fi

cleanup_conda() {
  if command -v conda >/dev/null 2>&1 && [ "${CONDA_DEFAULT_ENV:-}" = "$ENV_NAME" ]; then
    conda deactivate >/dev/null 2>&1 || true
  fi
}

pause_on_error() {
  code=$1
  if [ "$code" -ne 0 ]; then
    echo ""
    echo "An error occurred. Please take a screenshot and send it to the project maintainer."
    echo "Press Enter to close this window."
    read -r _
  fi
  cleanup_conda
  exit "$code"
}

cd "$PROJECT_ROOT" || pause_on_error 1

echo "[1/4] Checking Conda..."
CONDA_BASE=""
CONDA_EXE=""

check_conda_exe() {
  candidate_exe=$1
  if [ ! -x "$candidate_exe" ]; then
    return 1
  fi

  candidate_base="$("$candidate_exe" info --base 2>/dev/null || true)"
  if [ -z "$candidate_base" ]; then
    candidate_base="$(cd "$(dirname "$candidate_exe")/.." && pwd 2>/dev/null || true)"
  fi

  if [ -n "$candidate_base" ] && [ -f "$candidate_base/etc/profile.d/conda.sh" ]; then
    CONDA_EXE="$candidate_exe"
    CONDA_BASE="$candidate_base"
    return 0
  fi

  return 1
}

if command -v conda >/dev/null 2>&1; then
  check_conda_exe "$(command -v conda)" || true
fi

if [ -z "$CONDA_EXE" ]; then
  for candidate in \
    "$HOME/anaconda3/bin/conda" \
    "$HOME/opt/anaconda3/bin/conda" \
    "$HOME/miniconda3/bin/conda" \
    "$HOME/opt/miniconda3/bin/conda" \
    "$HOME/miniforge3/bin/conda" \
    "$HOME/opt/miniforge3/bin/conda" \
    "/opt/anaconda3/bin/conda" \
    "/opt/miniconda3/bin/conda" \
    "/opt/miniforge3/bin/conda"; do
    if check_conda_exe "$candidate"; then
      break
    fi
  done
fi

if [ -z "$CONDA_EXE" ] || [ -z "$CONDA_BASE" ] || [ ! -f "$CONDA_BASE/etc/profile.d/conda.sh" ]; then
  echo "Conda was not found. Please install Miniconda and run this file again."
  pause_on_error 1
fi

echo "Using existing Conda: $CONDA_EXE"
echo "Using Conda at: $CONDA_BASE"
echo "Using environment: $ENV_NAME"

# shellcheck source=/dev/null
source "$CONDA_BASE/etc/profile.d/conda.sh" || pause_on_error 1

echo "[2/4] Checking environment..."
if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  echo "Environment '$ENV_NAME' already exists."
  NEED_INSTALL=0
else
  echo "Creating environment '$ENV_NAME' with Python 3.11..."
  conda create -y -n "$ENV_NAME" python=3.11 || pause_on_error 1
  NEED_INSTALL=1
fi

conda activate "$ENV_NAME" || pause_on_error 1

echo "[3/4] Preparing Python packages..."
echo "If this is the first launch, the software may download large packages such as MediaPipe and OpenCV. This is normal."
if [ "$NEED_INSTALL" -eq 1 ]; then
  python -m pip install --upgrade pip || pause_on_error 1
  python -m pip install -r "$PROJECT_ROOT/requirements.txt" || pause_on_error 1
else
  echo "Packages are assumed ready. Skipping reinstall."
fi

echo "[4/4] Running camera preflight check..."
cd "$PROJECT_ROOT/calibration" || pause_on_error 1
python preflight_camera_check.py
STATUS=$?
if [ "$STATUS" -ne 0 ]; then
  echo ""
  echo "Camera preflight check failed or was cancelled. Please fix the issue before running calibration again."
  pause_on_error "$STATUS"
fi

echo "[4/4] Starting camera calibration..."
python calib.py calibration_settings.yaml
STATUS=$?
pause_on_error "$STATUS"
