"""Regenerate API_DOCUMENTATION.md from the live route table: python scripts/gen_api_docs.py"""
import inspect
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("ENVIRONMENT", "docs")
os.environ.setdefault("DATABASE_URL", "sqlite://")

from app.main import app  # noqa: E402

groups = defaultdict(list)
for r in app.routes:
    if not getattr(r, "methods", None) or r.path in ("/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"):
        continue
    doc = (inspect.getdoc(r.endpoint) or "").split("\n")[0]
    for m in sorted(r.methods - {"HEAD", "OPTIONS"}):
        groups[(r.tags or ["system"])[0]].append((r.path, m, doc))

lines = ["# FoodSavo API reference", "",
         "Generated from the running application (`python backend/scripts/gen_api_docs.py`).",
         "Interactive docs with request/response schemas: `https://api.foodsavo.com/docs`.", "",
         "Authentication: `Authorization: Bearer <access_token>` from `/auth/login`. Access tokens last "
         "`ACCESS_TOKEN_MINUTES`; renew with `POST /auth/refresh`. Every endpoint is scoped to the caller's "
         "organization; location-scoped endpoints return 404 for locations the caller can't access.",
         "", "Error format: `{\"detail\": \"human-readable message\"}`. 402 = feature not in plan or trial ended.", ""]
for tag in sorted(groups):
    lines += [f"## {tag}", "", "| Method | Path | Description |", "|---|---|---|"]
    for path, m, doc in sorted(set(groups[tag])):
        lines.append(f"| {m} | `{path}` | {doc.replace('|', '/')} |")
    lines.append("")
out = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "API_DOCUMENTATION.md")
open(out, "w", encoding="utf-8").write("\n".join(lines))
print(f"wrote {out}: {sum(len(v) for v in groups.values())} operations")
