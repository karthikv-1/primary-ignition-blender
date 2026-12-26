#!/usr/bin/env bash
set -euo pipefail

BLENDER_VERSION="4.5.18"
BLENDER_DIR_NAME="blender-${BLENDER_VERSION}-linux-x64"
BLENDER_TAR="${BLENDER_DIR_NAME}.tar.xz"
BLENDER_URL="https://download.blender.org/release/Blender4.5/${BLENDER_TAR}"
BLENDER_SHA256="1109ac2261edee8d1074283ddefc6f150a7590e1d6c73ac00144ce64cc81ffad"

OPT_DIR="${HOME}/.local/opt"
BIN_DIR="${HOME}/.local/bin"
BLENDER_HOME="${OPT_DIR}/${BLENDER_DIR_NAME}"

# Install Linux shared libraries required for headless Blender and ffmpeg.
sudo apt-get update -qq
DEBIAN_FRONTEND=noninteractive sudo apt-get install -y -qq --no-install-recommends \
  ca-certificates \
  curl \
  xz-utils \
  ffmpeg \
  libx11-6 \
  libxrender1 \
  libxfixes3 \
  libxi6 \
  libxkbcommon0 \
  libxcb1 \
  libxext6 \
  libsm6 \
  libice6 \
  libgl1 \
  libxau6 \
  libxdmcp6 \
  libglvnd0 \
  libglx0 \
  libuuid1 \
  libbsd0 \
  libmd0

# Install headless Blender 4.5.18 LTS into ~/.local/opt and symlink into ~/.local/bin.
mkdir -p "${OPT_DIR}" "${BIN_DIR}"
if [ ! -x "${BLENDER_HOME}/blender" ]; then
  tmp_dir="$(mktemp -d)"
  trap 'rm -rf "${tmp_dir}"' EXIT
  curl -fsSL "${BLENDER_URL}" -o "${tmp_dir}/${BLENDER_TAR}"
  echo "${BLENDER_SHA256}  ${tmp_dir}/${BLENDER_TAR}" | sha256sum -c -
  tar -xJf "${tmp_dir}/${BLENDER_TAR}" -C "${OPT_DIR}"
  rm -rf "${tmp_dir}"
  trap - EXIT
fi
ln -sfn "${BLENDER_HOME}/blender" "${BIN_DIR}/blender"

# Persist ~/.local/bin on PATH for non-interactive shells.
touch "${HOME}/.bashrc"
sed -i '/case \$- in/,/esac/d' "${HOME}/.bashrc" 2>/dev/null || true
grep -qxF 'export PATH="$HOME/.local/bin:$PATH"' "${HOME}/.bashrc" || \
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> "${HOME}/.bashrc"
export PATH="${BIN_DIR}:${PATH}"

# Install numpy and scipy in the active Python environment (idempotent check first).
if ! python3 -c "import numpy, scipy" >/dev/null 2>&1; then
  python3 -m pip install --no-input --quiet numpy scipy
fi

# Ensure scipy is also available in Blender's bundled Python without upgrading numpy 1.26.x.
BLENDER_PY="${BLENDER_HOME}/4.5/python/bin/python3.11"
if ! "${BLENDER_PY}" -c "import numpy, scipy" >/dev/null 2>&1; then
  "${BLENDER_PY}" -m pip install --no-input --quiet "scipy" "numpy==1.26.4"
fi

# Quick smoke checks.
blender --background --version >/dev/null
ffmpeg -version >/dev/null
python3 -c "import numpy, scipy"
"${BLENDER_PY}" -c "import numpy, scipy"
