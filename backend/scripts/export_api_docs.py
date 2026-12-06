"""Write docs/api/openapi.json and a readable docs/api/API.md from the running FastAPI app."""
import json
from pathlib import Path

from app.main import app

OUT = Path(__file__).resolve().parents[2] / "docs" / "api"


def main() -> None:
    spec = app.openapi()
    (OUT / "openapi.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    secured = {"/auth/login", "/auth/register"}
    lines = ["# Medora API", "", "Base path: `/api/v1`. Interactive docs run at `/api/docs` on the backend.", "",
             "Log in with `POST /auth/login`, then send `Authorization: Bearer <token>`.", "",
             "Every error has the shape `{\"error\": {\"code\", \"message\", \"message_th\", \"details\"}}`.", ""]
    groups: dict[str, list[str]] = {}
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            tag = (op.get("tags") or ["other"])[0]
            needs_auth = bool(op.get("security")) and path.replace("/api/v1", "") not in secured
            doc = (op.get("description") or "").split("\n")[0]
            groups.setdefault(tag, []).append(f"| {method.upper()} | `{path.replace('/api/v1', '')}` | {'yes' if needs_auth else 'no'} | {doc} |")
    for tag, rows in groups.items():
        lines += [f"## {tag.title()}", "", "| Method | Path | Login | Notes |", "|---|---|---|---|", *rows, ""]
    (OUT / "API.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{sum(len(r) for r in groups.values())} operations")


if __name__ == "__main__":
    main()
