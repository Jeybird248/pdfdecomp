#!/bin/bash
set -euo pipefail

# Submit a single PDF conversion as a Condor job.
#
# Usage:
#   ./condor/submit_single.sh <input.pdf> <output_dir> [bid] [pdfdecomp_flags]
#
# Examples:
#   ./condor/submit_single.sh /home/jyeon/papers/paper.pdf /fast/jyeon/pdfdecomp_output/paper
#   ./condor/submit_single.sh paper.pdf /fast/jyeon/out/paper 100 "--mode force-ocr --debug"

INPUT_PDF="${1:?Usage: $0 <input.pdf> <output_dir> [bid] [pdfdecomp_flags]}"
OUTPUT_DIR="${2:?Usage: $0 <input.pdf> <output_dir> [bid] [pdfdecomp_flags]}"
BID="${3:-100}"
EXTRA_FLAGS="${4:-}"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${REPO_ROOT}"

SIF_PATH="${PDFDECOMP_SIF:-/fast/jyeon/pdfdecomp_containers/pdfdecomp.sif}"

# Resolve to absolute path
INPUT_PDF="$(realpath "${INPUT_PDF}")"

if [ ! -f "${INPUT_PDF}" ]; then
    echo "ERROR: PDF not found: ${INPUT_PDF}" >&2
    exit 2
fi

if [ ! -f "${SIF_PATH}" ]; then
    echo "ERROR: SIF not found: ${SIF_PATH}" >&2
    exit 2
fi

echo "[submit_single] Input:  ${INPUT_PDF}"
echo "[submit_single] Output: ${OUTPUT_DIR}"
echo "[submit_single] SIF:    ${SIF_PATH}"

mkdir -p logs

if command -v condor_submit_bid >/dev/null 2>&1; then
    condor_submit_bid "${BID}" \
        -a "sif_path=${SIF_PATH}" \
        -a "input_pdf=${INPUT_PDF}" \
        -a "output_dir=${OUTPUT_DIR}" \
        -a "pdfdecomp_flags=${EXTRA_FLAGS}" \
        condor/convert.sub
else
    condor_submit \
        -a "sif_path=${SIF_PATH}" \
        -a "input_pdf=${INPUT_PDF}" \
        -a "output_dir=${OUTPUT_DIR}" \
        -a "pdfdecomp_flags=${EXTRA_FLAGS}" \
        condor/convert.sub
fi

echo "[submit_single] Submitted. Monitor with: condor_q"
