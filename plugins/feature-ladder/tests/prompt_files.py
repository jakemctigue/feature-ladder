"""Where the prompt text lives now: a core file plus the references it names.

The command, coordinator and orchestration prompts are each a small core with the
rest in plugins/feature-ladder/references/, read only when a switch or situation
applies. A test that asserts a phrase "is in the prompt" reads the core together
with the references it names (`with_refs`); the retired Claude app skill's rules
now live in the references, so those tests read `all_refs`.
"""
import re
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[1]
REFS = PLUGIN / "references"


def read(path):
    return Path(path).read_text(encoding="utf-8")


def named_refs(text):
    """The reference files whose file name appears in text."""
    return [p for p in sorted(REFS.glob("*.md")) if re.search(r"(?<![\w-])" + re.escape(p.name) + r"(?![\w.-])", text)]


def with_refs(path):
    """The core file's text followed by every reference it names."""
    text = read(path)
    return text + "".join("\n" + read(p) for p in named_refs(text))


def all_refs():
    return "\n".join(read(p) for p in sorted(REFS.glob("*.md")))
