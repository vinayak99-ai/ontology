"""MCP server for the research tools and skills.

    DEMO_DATA_DIR=demo_data/out python tools/research_server.py
"""
import functools
import inspect
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fastmcp import FastMCP  # noqa: E402

from research.registry import TOOLS  # noqa: E402
from research.store import ToolError, Workspace  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"


def build(data_dir):
    ws = Workspace(data_dir)
    mcp = FastMCP("research-tools", instructions=(SKILLS / "system_prompt.md").read_text())

    def wrap(fn):
        @functools.wraps(fn)
        def tool(*args, **kwargs):
            try:
                return fn(ws, *args, **kwargs)
            except ToolError as e:
                return {"error": str(e)}
        sig = inspect.signature(fn)
        tool.__signature__ = sig.replace(parameters=list(sig.parameters.values())[1:])
        return tool

    for fn in TOOLS.values():
        mcp.tool(wrap(fn))

    @mcp.tool
    def list_skills() -> list[dict]:
        """Skills are step-by-step research procedures. Pick the one that matches the question, then call get_skill."""
        out = []
        for p in sorted(SKILLS.glob("*/SKILL.md")):
            head = p.read_text().split("---")[1]
            meta = dict(line.split(": ", 1) for line in head.strip().splitlines() if ": " in line)
            out.append({"name": meta.get("name"), "description": meta.get("description")})
        return out

    @mcp.tool
    def get_skill(name: str) -> str:
        """Full steps for one skill."""
        path = SKILLS / name / "SKILL.md"
        if not path.exists():
            return f"Unknown skill {name}. Call list_skills."
        return path.read_text()

    return mcp, ws


if __name__ == "__main__":
    build(os.environ.get("DEMO_DATA_DIR", ROOT / "demo_data" / "out"))[0].run()
