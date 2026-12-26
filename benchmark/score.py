"""Does trafilatura name the right author of a page?

    python benchmark/score.py practice     # half of the pages, to work with
    python benchmark/score.py final        # the other half, from other websites

The pages and their authors are from trafilatura's own annotated corpus, tests/evaldata.json upstream. A page counts when every
author is right, compared as tests/eval_gate.py does it. No website is in both halves.

Writes result.json: for each page the score (1 when the author is right), and what must not get worse.
"""

import gzip
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from trafilatura.json_metadata import AUTHOR_SPLIT  # noqa: E402
from trafilatura.metadata import extract_metadata  # noqa: E402
from trafilatura.utils import load_html, normalize_unicode, remove_control_characters  # noqa: E402

SPLIT = AUTHOR_SPLIT.split
TESTS = ["tests/metadata_tests.py", "tests/json_metadata_tests.py"]


def plain(text: str) -> str:
    return " ".join(normalize_unicode(remove_control_characters(text)).split()).casefold()


def names(value: str | list[str] | None) -> list[str]:
    joined = "; ".join(value) if isinstance(value, list) else value or ""
    return sorted(name for name in map(plain, SPLIT(joined)) if name)


def score(url: str, page: dict, html: bytes) -> dict:
    took = []
    for _ in range(3):
        tree = load_html(html)
        began = time.perf_counter()
        found = extract_metadata(tree, default_url=url)
        took.append(time.perf_counter() - began)
    given, right = names(found.author), names(page["author"])
    rest = [plain(getattr(found, field) or "") == plain(page[field]) for field in ("title", "date") if page.get(field)]
    return {
        "id": url,
        "score": int(given == right),
        "values": {
            "wrong_name": int(bool(given) and given != right),
            "title_and_date_right": sum(rest) / len(rest),
            "milliseconds": 1000 * min(took),
        },
    }


def main(half: str) -> None:
    pages = json.loads((HERE / f"{half}.json").read_text(encoding="utf-8"))
    cases = [score(url, page, gzip.decompress((HERE / half / page["file"]).read_bytes())) for url, page in pages.items()]
    tests = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", *TESTS], cwd=HERE.parent, capture_output=True, text=True)
    for case in cases:
        case["values"]["failing_tests"] = int(tests.returncode != 0)
    Path("result.json").write_text(json.dumps({"cases": cases}, ensure_ascii=False, indent=1), encoding="utf-8")
    right = sum(case["score"] for case in cases)
    print(f"{right} of {len(cases)} authors are right ({right / len(cases):.1%})")
    if tests.returncode:
        print(tests.stdout[-2000:])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "practice")
