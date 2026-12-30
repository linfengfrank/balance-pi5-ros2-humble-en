#!/usr/bin/env bash
set -Eeuo pipefail

# Set up the Python environment and Tkinter for wheeltec_pid.py and pid_gui.py.
# Run this script from any directory; it installs the environment beside itself.

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: python3 is not installed or not on PATH." >&2
    exit 1
fi

if [[ ! -f requirements.txt ]]; then
    echo "Error: requirements.txt was not found beside this script." >&2
    exit 1
fi

PYTHON_VERSION="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
VENV_PACKAGE="python${PYTHON_VERSION}-venv"

echo "Installing ${VENV_PACKAGE}, python3-tk, and Python ${PYTHON_VERSION} support..."
if [[ "${EUID}" -eq 0 ]]; then
    apt-get update
    apt-get install -y "$VENV_PACKAGE" python3-tk
else
    if ! command -v sudo >/dev/null 2>&1; then
        echo "Error: run as root or install sudo to install ${VENV_PACKAGE}." >&2
        exit 1
    fi
    sudo apt-get update
    sudo apt-get install -y "$VENV_PACKAGE" python3-tk
fi

echo "Creating or updating the virtual environment..."
python3 -m venv .venv

echo "Installing Python requirements..."
.venv/bin/python -m pip install -r requirements.txt

echo
echo "Setup complete. Activate the environment in your current shell with:"
echo "  source \"${SCRIPT_DIR}/.venv/bin/activate\""
echo "Read the STM32 parameters with:"
echo "  python wheeltec_pid.py --port /dev/ttyACM0 get"
echo "Or launch the desktop GUI with:"
echo "  python pid_gui.py"
echo "Replace /dev/ttyACM0 in the command with the port connected to the STM32 USART1 adapter."
