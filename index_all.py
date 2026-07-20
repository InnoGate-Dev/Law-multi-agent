"""
index_all.py — Run once to index all law PDFs into their Qdrant collections.

Usage:
    python index_all.py                     # index every PDF (skips already-indexed)
    python index_all.py constitution        # index only the constitution
    python index_all.py --force             # re-index everything, even if data exists
    python index_all.py constitution --force
"""

import sys
import os

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import config
from vectoring import VectorStore
from core.logger import get_logger

logger = get_logger(__name__)

# ── Map: (pdf_path, collection_name) ─────────────────────────────────────────
DOCUMENTS = {
    "constitution":  (config.CONSTITUTION_PDF_PATH,       config.CONSTITUTION_COLLECTION_NAME),
    "muslim":        (config.MUSLIM_LAW_PDF_PATH,         config.MUSLIM_COLLECTION_NAME),
    "thesawalamai":  (config.THESAWALAMAI_LAW_PDF_PATH,   config.THESAWALAME_COLLECTION_NAME),
    "kandy":         (config.KANDY_LAW_PDF_PATH,          config.KANDY_COLLECTION_NAME),
    "criminal":      (config.CRIMINAL_LAW_PDF_PATH,       config.CRIMINAL_COLLECTION_NAME),
    "civil":         (config.CIVIL_LAW_PDF_PATH,          config.CIVIL_COLLECTION_NAME),
    "roman":         (config.ROMAN_LAW_PDF_PATH,          config.ROMAN_COLLECTION_NAME),
    "penal":         (config.PENAL_CODE_PDF_PATH,         config.PENAL_CODE_COLLECTION_NAME),
    "evidence":      (config.EVIDENCE_PDF_PATH,           config.EVIDENCE_COLLECTION_NAME),
}


def index_document(key: str, pdf_path: str, collection_name: str):
    if not pdf_path:
        logger.warning("[%s] PDF path not set in .env — skipping.", key)
        return

    if not os.path.exists(pdf_path):
        logger.error("[%s] PDF not found at '%s' — skipping.", key, pdf_path)
        return

    logger.info("=" * 60)
    logger.info("[%s] PDF      : %s", key, pdf_path)
    logger.info("[%s] Collection: %s", key, collection_name)
    logger.info("=" * 60)

    store = VectorStore(collection_name=collection_name)
    docs   = store.load_documents(pdf_path)
    chunks = store.split_documents(docs)
    store.index_documents(chunks)
    logger.info("[%s] Done ✓", key)


def main():
    args = sys.argv[1:]
    force = "--force" in args
    targets = [a for a in args if not a.startswith("--")]

    selected = {k: v for k, v in DOCUMENTS.items()
                if not targets or k in targets}

    if not selected:
        logger.error("No matching document key(s): %s. Valid keys: %s",
                     targets, list(DOCUMENTS.keys()))
        sys.exit(1)

    logger.info("Indexing %d document(s): %s", len(selected), list(selected.keys()))
    if force:
        logger.info("--force flag set: will re-index even if data already exists.")

    from qdrant_client import QdrantClient
    qclient = QdrantClient(url=config.QDRANT_URL, api_key=config.QDRANT_API_KEY)

    for key, (pdf_path, collection_name) in selected.items():
        # ── Skip already-indexed collections (unless --force) ──────────────────
        if not force:
            try:
                count = qclient.count(collection_name=collection_name).count
                if count > 0:
                    logger.info(
                        "[%s] Collection '%s' already has %d vectors — skipping. "
                        "Use --force to re-index.",
                        key, collection_name, count,
                    )
                    continue
            except Exception:
                pass  # collection may not exist yet; proceed normally

        try:
            index_document(key, pdf_path, collection_name)
        except Exception as e:
            logger.error("[%s] FAILED: %s", key, e, exc_info=True)

    logger.info("All indexing tasks complete.")


if __name__ == "__main__":
    main()
