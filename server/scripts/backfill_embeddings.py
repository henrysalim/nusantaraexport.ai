"""Isi embedding produk & buyer untuk matchmaking.

Pemakaian (dari folder server/):  python -m scripts.backfill_embeddings [--force]
Pastikan DATABASE_URL mengarah ke DB yang benar sebelum menjalankan.
"""
import sys

from app.services.matchmaking_service import backfill

if __name__ == "__main__":
    print(backfill(force="--force" in sys.argv))
