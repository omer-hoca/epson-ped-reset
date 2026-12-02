#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$ROOT_DIR/.venv/bin/python"
PYINSTALLER="$ROOT_DIR/.venv/bin/pyinstaller"

LIBUSB_PATH="$("$PYTHON" -c "import libusb_package; print(libusb_package.get_library_path())")"

if [[ ! -f "$LIBUSB_PATH" ]]; then
  echo "libusb-1.0.dylib bulunamadi: $LIBUSB_PATH" >&2
  exit 1
fi

cd "$ROOT_DIR"
export PYINSTALLER_CONFIG_DIR="$ROOT_DIR/build/.pyinstaller-cache"
mkdir -p "$PYINSTALLER_CONFIG_DIR"

"$PYINSTALLER" \
  --noconfirm \
  --clean \
  --windowed \
  --onedir \
  --name "Epson Ped Reset" \
  --paths "$ROOT_DIR/src" \
  --paths "$ROOT_DIR/vendor" \
  --add-data "$ROOT_DIR/data/models.pickle:data" \
  --add-data "$ROOT_DIR/vendor:vendor" \
  --add-binary "$LIBUSB_PATH:." \
  --collect-all epson_usb \
  --collect-all libusb_package \
  "$ROOT_DIR/src/app.py"

echo "Build tamamlandi: $ROOT_DIR/dist/Epson Ped Reset.app"
