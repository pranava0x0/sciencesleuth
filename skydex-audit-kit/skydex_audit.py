#!/usr/bin/env python3
"""Pick SkyDex findings to audit, blind, and score the outcome.

  flags  --repo SKYDEX [ids ...]              statement checks that survived hand inspection
  blind  --repo SKYDEX --out DIR [--n 300]    random entries with authors, links and status hidden, in sets of 20
  draw   --out DIR [--k 10]                   lock the scores, then mix the k riskiest with k random entries
  tally  --out DIR                            compare verdicts between the two groups

SKYDEX is a clone of github.com/macrogrants/skydex. `flags` uses that repository's scripts/check_finding.py
(MIT) to read entries. Needs Python 3.9+ and PyYAML. Nothing is sent anywhere.
"""
import argparse, collections, hashlib, importlib.util, json, math, pathlib, random, re, statistics, sys, time

import yaml

VERDICTS = ("supported", "partly supported", "undecided", "not supported", "already known")
FAILS = {"not supported", "already known"}
NEW = re.compile(r"(?<!\bnot )(?<!\bnot a )\b(new|newly|first|uncatalog\w*|unreported|previously unknown|discover\w*)\b", re.I)
FAILED_LOOKUP = re.compile(
    r"[^.\n]{0,70}(?:timed? ?out|unavailable|unreachable|\boffline\b|(?:was|were|is) down\b|returned (?:an )?error|HTTP [45]\d\d"
    r"|could not (?:be )?(?:search|quer|check|reach|retriev)\w*|\bnot (?:checked|searched|queried|reached|reachable))[^.\n]{0,60}", re.I)
P_PRODUCT = re.compile(r"p[_\w,{}]*\s*[×·*]\s*p[_\w,{}]*(?:\s*[×·*]\s*p[_\w,{}]*)+")
COMBINED_P = re.compile(r"fisher|brown'?s method|stouffer|harmonic mean p", re.I)
# fields that identify the author or give away the outcome
HIDE = {"id", "discoverer", "github", "credit", "images", "viewer", "viewer_data", "plot", "reproduce", "uat", "hunt",
        "withdrawn", "status", "equation", "orcid", "affiliation", "author", "reported_to", "data_credit", "superseded_by"}
# words in the finder's field that are tools or everyday words, not names
NOT_NAMES = {"Claude", "Anthropic", "OpenAI", "Codex", "Gemini", "Google", "Code", "Discovery", "Well", "Project", "Epic", "Sky",
             "Rush", "River", "Will", "Friend", "Anonymous", "University", "Institute", "Observatory", "Independent", "The", "With",
             "Gaia", "TESS", "Kepler", "Roman", "Euclid", "ZTF", "NASA", "ESA", "Team", "Survey", "Astronomy", "Research"}


def flags_for(meta, text):
    """Yield (check, message). A flag means "look here", never "the claim is wrong"."""
    m = P_PRODUCT.search(text)
    if m and not COMBINED_P.search(text):
        yield "p_product", f"p-values appear to be multiplied ('{m[0][:80]}'); a product of p-values is not a p-value"
    if NEW.search(f"{meta.get('claim')} {meta.get('claim_type')}"):
        known = meta.get("known_check")
        if not known:
            yield "no_known_check", "claims something new without a known_check record"
        else:
            m = FAILED_LOOKUP.search(str(known))
            if m:
                yield "lookup_failed", f"claims something new, but a prior-work lookup failed or was skipped: '{m[0].strip()}'"


def load_checker(repo):
    p = pathlib.Path(repo) / "scripts" / "check_finding.py"
    if not p.exists():
        sys.exit(f"{p} not found: --repo must be a clone of macrogrants/skydex")
    sys.path.insert(0, str(p.parent))
    spec = importlib.util.spec_from_file_location("check_finding", p)
    cf = importlib.util.module_from_spec(spec)
    sys.modules["check_finding"] = cf
    spec.loader.exec_module(cf)
    return cf


def split_entry(path):
    a, b = pathlib.Path(path).read_text(errors="replace").split("---", 2)[1:]
    return yaml.load(a, getattr(yaml, "CSafeLoader", yaml.SafeLoader)), b


def entry_text(meta, body):
    meta = {k: v for k, v in meta.items() if k not in ("viewer_data", "plot")}
    return yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=10**6) + "\n" + body


def blind_text(meta, body, limit=15000):
    body = re.sub(r"(?s)## Corrections.*?(?=\n## |\Z)", "", body)
    t = entry_text({k: v for k, v in meta.items() if k not in HIDE}, body)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"(?im)^.*(?:\*\*authors?:?\*\*|\borcid\b).*$", "[person]", t)
    t = re.sub(r"(?:https?://)?(?:www\.)?(?:skydex\.org|github\.com|zenodo\.org)/[^\s)\]'\"]+", "[link]", t)
    t = re.sub(r"(?:https?://doi\.org/|doi:\s*)?10\.5281/zenodo\.\d+", "[link]", t)
    t = re.sub(r"findings/(?:code|assets)/[^\s)\]'\"`]+", "[file]", t)
    if meta.get("id"):
        t = t.replace(str(meta["id"]), "[this entry]")
    finder = str(meta.get("discoverer") or "")
    for handle in re.findall(r"@([\w-]+)", finder):
        t = re.sub(rf"(?<!\w){re.escape(handle)}(?!\w)", "[person]", t, flags=re.I)
    # each part of the finder's name: capitalised words of any alphabet, matched with their capitals
    for name in set(re.findall(r"[^\W\d_][\w'\u2019-]{2,}", re.sub(r"@[\w-]+", "", finder))) - NOT_NAMES:
        if name[0].isupper():
            t = re.sub(rf"(?<!\w)(?:[^\W\d_]\. ?)*{re.escape(name)}(?!\w)", "[person]", t)
    t = re.sub(r"\(?@[\w-]+\)?", "[person]", t)
    return t if len(t) <= limit else t[:limit] + "\n[text cut here for length; do not count that against the entry]"


def cmd_flags(a):
    cf = load_checker(a.repo)
    unknown = [i for i in a.ids if not (pathlib.Path(a.repo) / "findings" / f"{i}.md").exists()]
    if unknown:
        sys.exit(f"no such entry: {', '.join(unknown)} (give the id without .md)")
    counts, bad = collections.Counter(), []
    for p in sorted((pathlib.Path(a.repo) / "findings").glob("*.md")):
        if p.stem.startswith("_") or (a.ids and p.stem not in a.ids):
            continue
        meta, body, err = cf.parse_frontmatter(p)
        if err or not isinstance(meta, dict):
            bad.append(p.stem)  # an unread entry must be visible, never a silent pass
            continue
        counts["entries"] += 1
        for check, msg in flags_for(meta, entry_text(meta, body)):
            counts[check] += 1
            print(json.dumps(dict(id=p.stem, check=check, message=msg), ensure_ascii=False))
    print(dict(counts), f"unreadable: {bad or 'none'}", file=sys.stderr)


def cmd_blind(a):
    root, out = pathlib.Path(a.repo) / "findings", pathlib.Path(a.out)
    if (out / "key.json").exists():
        sys.exit(f"{out}/key.json exists: use a new folder for each test")
    reviewed = {p.name.removesuffix(".md") for p in (root / "followups").iterdir()} if (root / "followups").is_dir() else set()
    pool, bad = {}, []
    for p in sorted(root.glob("*.md")):
        if p.stem.startswith("_") or p.stem in reviewed:
            continue
        try:
            meta, body = split_entry(p)
        except (ValueError, yaml.YAMLError):
            bad.append(p.stem)
            continue
        if not isinstance(meta, dict) or meta.get("withdrawn") or str(meta.get("status")) in ("withdrawn", "disputed"):
            continue
        if re.search(r"candidate|discovery", str(meta.get("claim_type"))) and 1500 < len(body) < 20000:
            pool[p.stem] = (meta, body)
    if len(pool) < a.n:
        sys.exit(f"only {len(pool)} entries qualify; lower --n")
    r = random.Random(a.seed)
    key = {f"N{i + 1:03d}": e for i, e in enumerate(r.sample(sorted(pool), a.n))}
    for rd in ("read1", "read2"):  # two readers per entry, in different random sets
        order = list(key)
        r.shuffle(order)
        (out / rd).mkdir(parents=True)
        for g in range(math.ceil(len(order) / 20)):
            (out / rd / f"set{g + 1:02d}.md").write_text("".join(
                f"\n\n######## ENTRY {n} ########\n{blind_text(*pool[key[n]])}" for n in order[g * 20:g * 20 + 20]))
    (out / "key.json").write_text(json.dumps(key, indent=0))
    print(f"{a.n} of {len(pool)} qualifying entries written to {out}; unreadable: {bad or 'none'}")
    hints = [n for n, e in key.items() if re.search(r"withdrawn|retracted|refuted", blind_text(*pool[e]), re.I)]
    print(f"Check by eye, the text mentions a withdrawal or refutation: {', '.join(hints) or 'none'}")
    print("Give each set file to a fresh reader with READER.md; save answers as scores_setNN.json beside it.")


def read_json_text(path, hint):
    if not path.exists():
        sys.exit(f"{path} not found: {hint}")
    return path.read_text()


def read_json(path, hint):
    return json.loads(read_json_text(path, hint))


def lock(out, name):
    h = hashlib.sha256((out / name).read_bytes()).hexdigest()
    with open(out / "LOCK.txt", "a") as f:
        f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {h} {name}\n")
    return h


def check_lock(out):
    """Stop if a file changed after draw. This catches accidents; keep a copy of LOCK.txt elsewhere to catch more."""
    locked = [line.split() for line in read_json_text(out / "LOCK.txt", "run draw first, or check --out").splitlines()]
    names = {name for _, _, name in locked}
    if not {"key.json", "scores.json", "groups_SEALED.json", "audit_list.json"} <= names:
        sys.exit(f"{out / 'LOCK.txt'} is incomplete: the draw cannot be trusted")
    for _, digest, name in locked:
        if not (out / name).exists() or hashlib.sha256((out / name).read_bytes()).hexdigest() != digest:
            sys.exit(f"{name} is missing or has changed since the draw: the comparison would not be valid")


def cmd_draw(a):
    out = pathlib.Path(a.out)
    if (out / "groups_SEALED.json").exists():
        sys.exit("groups are already drawn; drawing again would break the test")
    key, reads, used = read_json(out / "key.json", "run blind first, or check --out"), [], ["key.json"]
    for rd in ("read1", "read2"):
        s, files = {}, sorted((out / rd).glob("scores_*.json"))
        if not files:
            sys.exit(f"no scores_*.json in {out / rd}: run the readers first (READER.md)")
        used += [f"{rd}/{f.name}" for f in files]
        for f in files:
            for x in json.loads(f.read_text()):
                if type(x["p_fail"]) not in (int, float) or not 0 <= x["p_fail"] <= 100:
                    sys.exit(f"{f}: {x['entry']} has p_fail {x['p_fail']!r}, not a number from 0 to 100")
                if x["entry"] in s:
                    sys.exit(f"{f}: {x['entry']} was already scored in {rd}")
                s[x["entry"]] = x["p_fail"]
        if set(s) != set(key):
            sys.exit(f"{rd}: missing {sorted(set(key) - set(s))}, unexpected {sorted(set(s) - set(key))}")
        reads.append(s)
    if len(key) < 2 * a.k:
        sys.exit(f"{len(key)} entries are too few for two groups of {a.k}")
    score = {n: statistics.mean(s[n] for s in reads) for n in key}
    r = random.Random(a.seed)
    order = sorted(key)
    r.shuffle(order)  # breaks ties
    order.sort(key=lambda n: -score[n])
    top, rnd = order[:a.k], r.sample(order[a.k:], a.k)
    mix = top + rnd
    r.shuffle(mix)
    (out / "scores.json").write_text(json.dumps({key[n]: score[n] for n in key}, indent=0))
    (out / "groups_SEALED.json").write_text(json.dumps({key[n]: "riskiest" if n in top else "random" for n in mix}))
    (out / "audit_list.json").write_text(json.dumps({f"A{i + 1:02d}": key[n] for i, n in enumerate(mix)}, indent=0))
    for f in used + ["scores.json", "groups_SEALED.json", "audit_list.json"]:
        print(lock(out, f), f)
    print("Audit everything in audit_list.json with AUDITOR.md before opening groups_SEALED.json or scores.json.")


def fisher_greater(a, b, c, d):
    """One-sided Fisher exact test: chance of at least a in the first cell with the margins fixed."""
    n, row, col = a + b + c + d, a + b, a + c
    return sum(math.comb(col, k) * math.comb(n - col, row - k) for k in range(a, min(row, col) + 1)) / math.comb(n, row)


def cmd_tally(a):
    out = pathlib.Path(a.out)
    check_lock(out)
    ids, groups = (read_json(out / f, "run draw first, or check --out") for f in ("audit_list.json", "groups_SEALED.json"))
    v = read_json(out / "verdicts.json", 'write it as {"A01": "supported", ...}, one verdict per audit')
    if set(v) != set(ids) or not set(v.values()) <= set(VERDICTS):
        sys.exit(f"verdicts.json needs one verdict for each of {len(ids)} audits, chosen from: {', '.join(VERDICTS)}")
    c = {g: collections.Counter(v[x] for x in ids if groups[ids[x]] == g) for g in ("riskiest", "random")}
    for g in c:
        print(g, {k: c[g][k] for k in VERDICTS})
    n = {g: sum(c[g].values()) - c[g]["undecided"] for g in c}  # an undecided audit is not a pass
    bad = {g: sum(c[g][k] for k in FAILS) for g in c}
    print(f"failed, of the audits that reached a verdict: {bad['riskiest']} of {n['riskiest']} against {bad['random']} of {n['random']}")
    if not all(n.values()):
        print("no comparison: one group has no audit that reached a verdict")
    else:
        p = fisher_greater(bad["riskiest"], n["riskiest"] - bad["riskiest"], bad["random"], n["random"] - bad["random"])
        print(f"one-sided p = {p:.3f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("flags"); p.add_argument("ids", nargs="*"); p.add_argument("--repo", required=True)
    p = sub.add_parser("blind"); p.add_argument("--repo", required=True); p.add_argument("--out", required=True)
    p.add_argument("--n", type=int, default=300, help="entries to draw (default 300)")
    p.add_argument("--seed", type=int, default=1, help="change for a different random draw")
    p = sub.add_parser("draw"); p.add_argument("--out", required=True)
    p.add_argument("--k", type=int, default=10, help="entries in each group (default 10)")
    p.add_argument("--seed", type=int, default=1, help="change for a different random draw")
    p = sub.add_parser("tally"); p.add_argument("--out", required=True)
    a = ap.parse_args()
    {"flags": cmd_flags, "blind": cmd_blind, "draw": cmd_draw, "tally": cmd_tally}[a.cmd](a)


if __name__ == "__main__":
    main()
