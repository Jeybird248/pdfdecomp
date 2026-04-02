#!/bin/bash
set -euo pipefail

# Submit a batch of PDFs as individual Condor jobs.
#
# Usage:
#   ./condor/submit_batch.sh <pdf_dir> <output_root> [bid] [pdfdecomp_flags]
#
# Examples:
#   ./condor/submit_batch.sh /home/jyeon/papers /fast/jyeon/pdfdecomp_output
#   ./condor/submit_batch.sh /home/jyeon/papers /fast/jyeon/pdfdecomp_output 100 "--mode force-ocr --debug"

PDF_DIR="${1:?Usage: $0 <pdf_dir> <output_root> [bid] [pdfdecomp_flags]}"
OUTPUT_ROOT="${2:?Usage: $0 <pdf_dir> <output_root> [bid] [pdfdecomp_flags]}"
BID="${3:-100}"
EXTRA_FLAGS="${4:-}"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${REPO_ROOT}"

SIF_PATH="${PDFDECOMP_SIF:-/fast/jyeon/pdfdecomp_containers/pdfdecomp.sif}"

# Verify SIF exists
if [ ! -f "${SIF_PATH}" ]; then
    echo "ERROR: SIF not found: ${SIF_PATH}" >&2
    echo "Build with: ./scripts/build_container.sh slim --sif" >&2
    echo "Then copy to: ${SIF_PATH}" >&2
    exit 2
fi

# Verify PDF directory
if [ ! -d "${PDF_DIR}" ]; then
    echo "ERROR: PDF directory not found: ${PDF_DIR}" >&2
    exit 2
fi

# Generate pdf_list.txt for the queue
PDF_LIST="condor/pdf_list.txt"
: > "${PDF_LIST}"

count=0
for pdf in "${PDF_DIR}"/*.pdf; do
    [ -f "${pdf}" ] || continue
    basename="$(basename "${pdf}" .pdf)"
    echo "${pdf} ${basename}" >> "${PDF_LIST}"
    count=$((count + 1))
done

if [ "${count}" -eq 0 ]; then
    echo "No PDF files found in ${PDF_DIR}" >&2
    exit 1
fi

echo "[submit_batch] Found ${count} PDFs in ${PDF_DIR}"
echo "[submit_batch] Output root: ${OUTPUT_ROOT}"
echo "[submit_batch] SIF: ${SIF_PATH}"
echo "[submit_batch] Bid: ${BID}"
if [ -n "${EXTRA_FLAGS}" ]; then
    echo "[submit_batch] Extra flags: ${EXTRA_FLAGS}"
fi

# Create log and output directories
mkdir -p logs
mkdir -p "${OUTPUT_ROOT}"

# Submit
if command -v condor_submit_bid >/dev/null 2>&1; then
    condor_submit_bid "${BID}" \
        -a "sif_path=${SIF_PATH}" \
        -a "output_root=${OUTPUT_ROOT}" \
        -a "pdfdecomp_flags=${EXTRA_FLAGS}" \
        condor/batch.sub
else
    condor_submit \
        -a "sif_path=${SIF_PATH}" \
        -a "output_root=${OUTPUT_ROOT}" \
        -a "pdfdecomp_flags=${EXTRA_FLAGS}" \
        condor/batch.sub
fi

echo "[submit_batch] Submitted ${count} jobs."
echo "[submit_batch] Monitor with: condor_q"
echo "[submit_batch] Logs in: ${REPO_ROOT}/logs/"
