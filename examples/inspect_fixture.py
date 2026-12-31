"""Show expected results from the fixture without running a database."""

import json
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "tests/fixtures/cosine.json"
fixture = json.loads(path.read_text())
print("Query", fixture["query"])
for name, distance in fixture["expected"]:
    print(f"{name:12}  expected cosine distance = {distance}")
