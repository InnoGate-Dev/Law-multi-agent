"""
drop_collections.py — Delete all law collections in Qdrant so they can be
recreated with the correct 384-dim vector size for Qdrant Inference.

Usage:
    python drop_collections.py          # preview which collections exist
    python drop_collections.py --drop   # actually delete them
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from qdrant_client import QdrantClient
from config import config

COLLECTIONS = [
    config.CONSTITUTION_COLLECTION_NAME,
    config.MUSLIM_COLLECTION_NAME,
    config.THESAWALAME_COLLECTION_NAME,
    config.KANDY_COLLECTION_NAME,
    config.CRIMINAL_COLLECTION_NAME,
    config.CIVIL_COLLECTION_NAME,
    config.ROMAN_COLLECTION_NAME,
    config.PENAL_CODE_COLLECTION_NAME,
    config.EVIDENCE_COLLECTION_NAME,
]

client = QdrantClient(
    url=config.QDRANT_URL,
    api_key=config.QDRANT_API_KEY,
    check_compatibility=False,
)

do_drop = "--drop" in sys.argv

print(f"\nQdrant URL: {config.QDRANT_URL}\n")

for name in COLLECTIONS:
    exists = client.collection_exists(name)
    if exists:
        info = client.get_collection(name)
        vsize = info.config.params.vectors.size
        count = client.count(collection_name=name).count
        status = f"EXISTS  | vectors={count} | dim={vsize}"
    else:
        status = "MISSING"

    print(f"  {'[DROP]' if (do_drop and exists) else '      '} {name:45s} {status}")
    if do_drop and exists:
        client.delete_collection(name)

if do_drop:
    print("\n✅ All collections deleted. Run `python index_all.py` to reindex.\n")
else:
    print("\nRun with --drop to delete collections:  python drop_collections.py --drop\n")
