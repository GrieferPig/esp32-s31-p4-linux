# SPDX-License-Identifier: BSD-2-Clause
"""Check the source revisions in a locally built S31 archive."""
import json
import sys
from pathlib import Path

manifest, producer, linux = sys.argv[1:]
sources = json.loads(Path(manifest).read_text())["provenance"]["sources"]
for name, expected in (("project", producer), ("linux", linux)):
    actual = sources[name]["commit"]
    if actual != expected:
        sys.exit(f"S31 firmware expects {name} {expected}, got {actual}")
for name, source in sources.items():
    if source["dirty"]:
        sys.exit(f"S31 firmware was built with uncommitted changes in {name}")
