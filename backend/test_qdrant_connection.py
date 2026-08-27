"""
Quick sanity check: run this to confirm your Qdrant URL + API key work
before running the full backend.

Usage:
    cd backend
    python test_qdrant_connection.py
"""

from qdrant_client import QdrantClient
from config import QDRANT_URL, QDRANT_API_KEY

print(f"Connecting to: {QDRANT_URL}")
print(f"Using API key: {'Yes' if QDRANT_API_KEY else 'No (local mode)'}")

try:
    client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY or None)
    collections = client.get_collections()
    print("\n✅ Connected successfully!")
    print(f"Existing collections: {[c.name for c in collections.collections]}")
except Exception as e:
    print(f"\n❌ Connection failed: {e}")
    print("\nCheck:")
    print("- Is QDRANT_URL correct (including https:// and port if cloud)?")
    print("- If using Qdrant Cloud, is QDRANT_API_KEY set?")
    print("- If using local Docker, is the container actually running? (docker ps)")