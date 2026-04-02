#!/bin/bash
set -euo pipefail

# Wrapper script for running pdfdecomp inside Apptainer.
# Handles bind mounts, --contain isolation, and tmpdir setup.
#
# Usage:
#   ./scripts/run_apptainer.sh <sif_path> convert <input.pdf> -o <output_dir> [flags...]
#   ./scripts/run_apptainer.sh <sif_path> batch <input_dir> -o <output_dir> [flags...]
#   ./scripts/run_apptainer.sh <sif_path> inspect <input.pdf>
#
# Environment variables:
#   PDFDECOMP_SIF       — path to SIF file (alternative to first arg)
#   PDFDECOMP_TMPDIR    — scratch directory for temp files (default: /tmp/pdfdecomp_$$)
#   PDFDECOMP_THREADS   — override OMP_NUM_THREADS (default: 4)

SIF="${PDFDECOMP_SIF:-${1:-}}"
if [ -z "${SIF}" ] || [ ! -f "${SIF}" ]; then
    echo "Usage: $0 <sif_path> <command> [args...]" >&2
    echo "  or set PDFDECOMP_SIF=/path/to/pdfdecomp.sif" >&2
    exit 2
fi

# If SIF was the first arg, shift it off so remaining args are the pdfdecomp command
if [ "${1:-}" = "${SIF}" ]; then
    shift
fi

# Set up scratch directory — must be a real filesystem, not the 64MB tmpfs overlay
SCRATCH="${PDFDECOMP_TMPDIR:-/tmp/pdfdecomp_$$}"
mkdir -p "${SCRATCH}"

# Thread count — auto-detect from Slurm/Condor or use env var
THREADS="${PDFDECOMP_THREADS:-4}"
if [ -n "${SLURM_CPUS_PER_TASK:-}" ]; then
    THREADS="${SLURM_CPUS_PER_TASK}"
elif [ -n "${_CONDOR_NPROCS:-}" ]; then
    THREADS="${_CONDOR_NPROCS}"
fi

# Build bind mount list
# Always bind /fast and /home for shared filesystem access
BINDS=""
BINDS="${BINDS} -B /fast:/fast"
BINDS="${BINDS} -B /home:/home"
BINDS="${BINDS} -B ${SCRATCH}:/tmp/pdfdecomp"

# If PDFDECOMP_EXTRA_BINDS is set, add those too
if [ -n "${PDFDECOMP_EXTRA_BINDS:-}" ]; then
    BINDS="${BINDS} -B ${PDFDECOMP_EXTRA_BINDS}"
fi

echo "[pdfdecomp] SIF:     ${SIF}"
echo "[pdfdecomp] Scratch: ${SCRATCH}"
echo "[pdfdecomp] Threads: ${THREADS}"
echo "[pdfdecomp] Command: $*"

apptainer run \
    --contain \
    --cleanenv \
    ${BINDS} \
    --env "OMP_NUM_THREADS=${THREADS}" \
    --env "MKL_NUM_THREADS=${THREADS}" \
    --env "OPENBLAS_NUM_THREADS=${THREADS}" \
    --env "ONNXRUNTIME_NUM_THREADS=${THREADS}" \
    --env "TMPDIR=/tmp/pdfdecomp" \
    "${SIF}" \
    "$@"

RC=$?

# Clean up scratch
rm -rf "${SCRATCH}" 2>/dev/null || true

exit ${RC}
