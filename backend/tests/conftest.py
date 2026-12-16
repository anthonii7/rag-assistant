import os
import sys

# Use a separate ChromaDB folder for tests so real data is never touched
os.environ.setdefault("CHROMA_PATH", "./test_chroma")

# Let the tests import main.py from the backend folder
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
