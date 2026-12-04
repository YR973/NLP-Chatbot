"""One-time setup (needs the network): save the three local models under models/ so everything afterwards runs offline.
Exact identifiers (no weights are committed to git):
  sentence-transformers/all-MiniLM-L6-v2        embeddings, 22M params, fp32, Apache-2.0
  cross-encoder/ms-marco-MiniLM-L-6-v2          reranker / confidence scorer, 22M params, fp32, Apache-2.0
  distilbert-base-uncased                       BERTScore backbone (6 layers), 66M params, fp32, Apache-2.0
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from sentence_transformers import CrossEncoder, SentenceTransformer
from transformers import AutoModel, AutoTokenizer

# Download from the Hugging Face hub, then save plain local copies that config.yaml points to.
SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2").save(str(ROOT / "models/all-MiniLM-L6-v2"))
CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2").save(str(ROOT / "models/ms-marco-MiniLM-L-6-v2"))
AutoTokenizer.from_pretrained("distilbert-base-uncased").save_pretrained(str(ROOT / "models/distilbert-base-uncased"))
AutoModel.from_pretrained("distilbert-base-uncased").save_pretrained(str(ROOT / "models/distilbert-base-uncased"))
print("models saved under", ROOT / "models")
