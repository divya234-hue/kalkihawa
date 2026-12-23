"""Write config/model_phase3b.json: the SHA-256 of every file in models/phase3b/.

  .\\.venv\\Scripts\\python.exe scripts\\hash_models.py

The API and the daily job load the model with final_model.load_model_version("phase3b"),
which refuses to load if any file differs from these hashes. Refuses to overwrite without --force.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kalkihawa import config  # noqa: E402
from kalkihawa.final_model import file_hashes, load_model_version, version_file  # noqa: E402

VERSION = "phase3b"
parser = argparse.ArgumentParser()
parser.add_argument("--force", action="store_true", help="overwrite an existing hash file")
args = parser.parse_args()

out = version_file(VERSION)
if out.exists() and not args.force:
    sys.exit(f"{out.name} already exists. The frozen model must not change; use --force only on purpose.")
folder = config.ROOT / "models" / VERSION
hashes = file_hashes(folder)
out.write_text(json.dumps({"model_version": VERSION, "folder": f"models/{VERSION}", "sha256": hashes}, indent=2) + "\n",
               encoding="utf-8")
print(f"Wrote config/{out.name} with {len(hashes)} files:")
for name, digest in hashes.items():
    print(f"  {name:15s} {digest}")
models = load_model_version(VERSION)
print(f"Reload with hash check: OK ({len(models.boosters)} boosters, version {models.version})")
