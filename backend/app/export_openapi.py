"""Write the API's OpenAPI schema to ``backend/openapi.json``.

The frontend generates its TypeScript types from this file (``npm run gen:api``), so the
two stay in sync. Run from ``backend/``: ``python -m app.export_openapi``.
"""

import json
import sys
from pathlib import Path

from app.main import app

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "openapi.json"


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    target.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n", "utf-8")
    print(f"wrote {target}")


if __name__ == "__main__":
    main()
