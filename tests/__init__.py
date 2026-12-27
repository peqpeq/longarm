"""Tests run against a throwaway configuration: python -m unittest"""
import os, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ["LONGARM_CONFIG_DIR"] = tempfile.mkdtemp(prefix="longarm-test-")
