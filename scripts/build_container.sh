#!/bin/bash
set -euo pipefail

# Build pdfdecomp container image.
#
# Usage:
#   ./scripts/build_container.sh [mode] [options]
#
# Modes:
#   docker [target]     Build Docker image (target: slim|full|api, default: slim)
#   docker --sif        Build Docker image + convert to Apptainer SIF
#   apptainer           Build SIF directly from containers/pdfdecomp.def
#
# Examples:
#   ./scripts/build_container.sh docker slim --sif
#   ./scripts/build_container.sh apptainer

cd "$(dirname "$0")/.."

MODE="${1:-docker}"
shift || true

# ── Apptainer common settings ──
_setup_apptainer() {
    export APPTAINER_TMPDIR="${APPTAINER_TMPDIR:-${HOME}/apptainer_tmp}"
    export APPTAINER_CACHEDIR="${APPTAINER_CACHEDIR:-/fast/${USER:-$(id -un)}/apptainer_cache}"
    export APPTAINER_SQUASHFS_OPTS="${APPTAINER_SQUASHFS_OPTS:--no-xattrs -processors 1 -mem 1024M -comp gzip}"
    export APPTAINER_MKSQUASHFS_PROCS="${APPTAINER_MKSQUASHFS_PROCS:-1}"
    export APPTAINER_MKSQUASHFS_MEM="${APPTAINER_MKSQUASHFS_MEM:-1024M}"
    export APPTAINER_BIND=""

    mkdir -p "${APPTAINER_TMPDIR}" "${APPTAINER_CACHEDIR}"

    echo "[build] APPTAINER_TMPDIR=${APPTAINER_TMPDIR}"
    echo "[build] APPTAINER_CACHEDIR=${APPTAINER_CACHEDIR}"
    echo "[build] APPTAINER_SQUASHFS_OPTS=${APPTAINER_SQUASHFS_OPTS}"
}

_fakeroot_flag() {
    if [ "$(id -u)" -ne 0 ]; then
        echo "--fakeroot"
    fi
}

# ── Mode: docker ──
if [[ "${MODE}" == "docker" ]]; then
    TARGET="${1:-slim}"
    BUILD_SIF=false
    # Parse remaining args
    for arg in "$@"; do
        case "${arg}" in
            --sif) BUILD_SIF=true ;;
            slim|full|api) TARGET="${arg}" ;;
        esac
    done

    IMAGE_TAG="pdfdecomp:${TARGET}"
    echo "[build] Building Docker image: ${IMAGE_TAG} (target: ${TARGET})"

    docker build \
        --target "${TARGET}" \
        -t "${IMAGE_TAG}" \
        .

    echo "[build] Docker image built: ${IMAGE_TAG}"
    docker images "${IMAGE_TAG}" --format "  Size: {{.Size}}"

    # Smoke test
    echo "[build] Smoke test..."
    if [[ "${TARGET}" == "api" ]]; then
        docker run --rm "${IMAGE_TAG}" --version 2>/dev/null || echo "  (api target: uvicorn entrypoint)"
    else
        docker run --rm "${IMAGE_TAG}" --help > /dev/null 2>&1 && echo "  --help: OK" || echo "  --help: WARN"
    fi

    # Optional Apptainer SIF conversion from Docker image
    if [[ "${BUILD_SIF}" == "true" ]]; then
        _setup_apptainer

        SIF_DIR="${PDFDECOMP_SIF_DIR:-/fast/${USER:-$(id -un)}/pdfdecomp_containers}"
        mkdir -p "${SIF_DIR}"
        SIF_FILE="${SIF_DIR}/pdfdecomp.sif"

        echo "[build] Converting Docker image → Apptainer SIF: ${SIF_FILE}"

        apptainer build $(_fakeroot_flag) "${SIF_FILE}" "docker-daemon://${IMAGE_TAG}"

        echo "[build] SIF built: ${SIF_FILE}"
        ls -lh "${SIF_FILE}"
    fi

# ── Mode: apptainer (direct build from .def) ──
elif [[ "${MODE}" == "apptainer" ]]; then
    DEF_FILE="containers/pdfdecomp.def"
    if [ ! -f "${DEF_FILE}" ]; then
        echo "[build] ERROR: .def file not found: ${DEF_FILE}" >&2
        exit 2
    fi

    _setup_apptainer

    SIF_DIR="${PDFDECOMP_SIF_DIR:-/fast/${USER:-$(id -un)}/pdfdecomp_containers}"
    mkdir -p "${SIF_DIR}"
    SIF_FILE="${SIF_DIR}/pdfdecomp.sif"

    echo "[build] Building Apptainer SIF directly from: ${DEF_FILE}"
    echo "[build] Output: ${SIF_FILE}"

    apptainer build $(_fakeroot_flag) "${SIF_FILE}" "${DEF_FILE}"

    echo "[build] SIF built: ${SIF_FILE}"
    ls -lh "${SIF_FILE}"

    # Smoke test
    echo "[build] Smoke test..."
    apptainer run --contain -B /home:/home "${SIF_FILE}" --help > /dev/null 2>&1 \
        && echo "  --help: OK" \
        || echo "  --help: WARN (may need bind mounts)"

else
    echo "Usage: $0 {docker|apptainer} [options]" >&2
    echo "" >&2
    echo "  docker [slim|full|api] [--sif]   Build via Docker, optionally convert to SIF" >&2
    echo "  apptainer                         Build SIF directly from .def file" >&2
    exit 2
fi

echo "[build] Done."
