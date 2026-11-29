"""Editorial review of the packs (SPEC §16, v18): read a sample of every kind of question, throw out the bad ones.

    uv run python -m trivela_data.review --game tiro_secco [--n 3] [--seed 1]   # writes data/review/tiro_secco.md
    uv run python -m trivela_data.review --ban <id> --why "opzioni ambigue"      # adds the id to static/blacklist.json

The sample takes `n` questions from every generator (the small ones are read as often as the big ones). A banned id
is left out at the next `generate`. This is the author's tool: the players never get a «contesta» button (invariant 3).
"""

from __future__ import annotations

import argparse
import json
import random

from .paths import PACKS_OUT, ROOT

BLACKLIST = ROOT / "static" / "blacklist.json"
OUT = ROOT / "review"


def describe(it: dict) -> list[str]:
    """The question as the players see it, then the answer and the script."""
    lines = []
    for k in ("title", "question", "competition", "description", "definition"):
        if it.get(k):
            lines.append(f"- **{k}**: {it[k]}")
    if "options" in it:
        lines.append("- **opzioni**: " + " · ".join(("✔ " if i == it.get("correct") else "") + o for i, o in enumerate(it["options"])))
    if "answer" in it:
        lines.append(f"- **risposta**: {it['answer'].get('display')}")
    if "clues" in it:
        lines.append("- **indizi**: " + " · ".join(str(c.get("text", c)) for c in it["clues"]))
    for k, f in (("members", "name"), ("ranking", "name"), ("chain", "name")):
        if it.get(k):
            lines.append(f"- **{k}**: " + ", ".join(str(m.get(f)) + (f" ({m.get('label') or m.get('value')})" if k != "members" else "") for m in it[k]))
    lines.append(f"- **copione**: {it.get('script', '')}")
    return lines


def sample(game: str, n: int, seed: int) -> str:
    items = json.loads((PACKS_OUT / "games" / f"{game}.json").read_text(encoding="utf-8"))
    by: dict[str, list[dict]] = {}
    for it in items:
        by.setdefault(it["generator"], []).append(it)
    r = random.Random(seed)
    out = [f"# Revisione: {game} ({len(items)} domande, {len(by)} generatori, seme {seed})", "",
           "Per scartare una domanda: `uv run python -m trivela_data.review --ban <id> --why \"motivo\"`.", ""]
    for gen in sorted(by):
        out += [f"## {gen} ({len(by[gen])})", ""]
        for it in r.sample(by[gen], min(n, len(by[gen]))):
            out += [f"### `{it['id']}` · anni {it['yearMin']}–{it['yearMax']} · fama {it['fame']}", *describe(it), ""]
    return "\n".join(out)


def ban(iid: str, why: str) -> None:
    data = json.loads(BLACKLIST.read_text(encoding="utf-8")) if BLACKLIST.exists() else {"ids": [], "why": {}}
    if iid not in data["ids"]:
        data["ids"].append(iid)
        data["ids"].sort()
    data.setdefault("why", {})[iid] = why
    BLACKLIST.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game")
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--ban")
    ap.add_argument("--why", default="")
    a = ap.parse_args()
    if a.ban:
        ban(a.ban, a.why)
        print(f"{a.ban} scartata: sparirà alla prossima generazione.")
        return
    if not a.game:
        raise SystemExit("Indica --game <id> oppure --ban <id>.")
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{a.game}.md"
    path.write_text(sample(a.game, a.n, a.seed), encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
