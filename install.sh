#!/usr/bin/env bash
set -euo pipefail

REPOSITORY="wutongxiyuv587/opencc-php-persistent"
RELEASE="v1.0.2"
CHECK_ONLY=0
for argument in "$@"; do
    if [[ "$argument" == "--check" || "$argument" == "--help" || "$argument" == "-h" ]]; then
        CHECK_ONLY=1
    fi
done

if [[ "$CHECK_ONLY" == 0 && "$EUID" != 0 ]]; then
    echo "请以 root 运行安装，或使用 sudo bash install.sh。" >&2
    exit 1
fi

# Installing Python is part of dependency setup; no virtualenv or pip is used.
if [[ "$CHECK_ONLY" == 0 && "${OPENCC_SKIP_DEPENDENCIES:-0}" != 1 ]]; then
    if command -v apt-get >/dev/null 2>&1; then
        export DEBIAN_FRONTEND=noninteractive
        apt-get update
        apt-get install -y --no-install-recommends build-essential cmake python3 xz-utils curl ca-certificates
    elif command -v dnf >/dev/null 2>&1; then
        dnf install -y gcc gcc-c++ make cmake python3 xz curl ca-certificates
    else
        echo "未自动识别包管理器，请预装 C/C++ 编译器、make、cmake、python3、xz、curl 后，设置 OPENCC_SKIP_DEPENDENCIES=1 重试。" >&2
        exit 1
    fi
fi

command -v python3 >/dev/null 2>&1 || { echo "请先安装 python3。" >&2; exit 1; }

LOCAL_DIRECTORY=""
if [[ -f "${BASH_SOURCE[0]:-}" ]]; then
    LOCAL_DIRECTORY="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
fi
if [[ -n "$LOCAL_DIRECTORY" && -f "$LOCAL_DIRECTORY/install.py" ]]; then
    exec python3 "$LOCAL_DIRECTORY/install.py" "$@"
fi

TEMP_DIRECTORY="$(mktemp -d /tmp/opencc-download-XXXXXXXX)"
trap 'rm -rf -- "$TEMP_DIRECTORY"' EXIT
curl --fail --location --connect-timeout 20 --max-time 180 \
    "https://github.com/${REPOSITORY}/archive/refs/tags/${RELEASE}.tar.gz" \
    --output "$TEMP_DIRECTORY/release.tar.gz"
mkdir "$TEMP_DIRECTORY/project"
tar -xzf "$TEMP_DIRECTORY/release.tar.gz" --strip-components=1 -C "$TEMP_DIRECTORY/project"
python3 "$TEMP_DIRECTORY/project/install.py" "$@"
