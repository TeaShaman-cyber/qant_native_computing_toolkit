"""Source-scope CRAP proxy: RCA decision count and LLVM code regions.

Not basis-path or branch coverage. Coordinate union is within one build only.
Missing or ambiguous attribution is UNKNOWN, not zero coverage.
"""
import argparse
import hashlib
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path


def scopes(space):
    if space["kind"] == "function":
        if space["name"] != "<anonymous>":
            yield space
        return
    for child in space.get("spaces", []):
        yield from scopes(child)


def complexity(space):
    m = space["metrics"]
    # One base path for the enclosing function; count decisions in closures too.
    return int(m["cyclomatic"]["sum"] - m["nom"]["total"] + 1)


def regions(function, filename):
    return [r for r in function["regions"]
            if r[7] == 0 and function["filenames"][r[5]] == filename]


def owner(function, name):
    return function["name"] == name or bool(re.search(
        rf"{len(name)}{re.escape(name)}", function["name"]))


def observe(scope, functions, filename):
    start, end = scope["start_line"], scope["end_line"]
    name = scope["name"]
    candidates = []
    for f in functions:
        rs = regions(f, filename)
        if rs and owner(f, name) and min(r[0] for r in rs) >= start and max(r[2] for r in rs) <= end:
            candidates.append((f, rs))
    roots = [(f, rs) for f, rs in candidates
             if min(r[0] for r in rs) == start and max(r[2] for r in rs) == end]
    if not roots:
        return None
    # Match the entire source scope, not an arbitrary overlapping file line.
    # Generic instantiations and closures sharing source coordinates are unioned
    # only in this build. Retain the instance count for interpretation.
    counts = {}
    for _, rs in candidates:
        for r in rs:
            k = tuple(r[:4])
            counts[k] = max(counts.get(k, 0), r[4])
    if not counts:
        return None
    n = len(counts)
    hit = sum(v > 0 for v in counts.values())
    cc = complexity(scope)
    return {"regions": n, "covered": hit, "root_instances": len(roots),
            "records": len(candidates), "coverage": hit / n,
            "crap_region_proxy": cc + cc**2 * (1 - hit/n)**3}


def line_counts(path):
    files = defaultdict(dict)
    current = None
    for line in path.read_text().splitlines():
        if line.startswith("SF:"):
            filename = line[3:]
            current = filename.split("/qant-src/")[1] if "/qant-src/src/" in filename else None
        elif line.startswith("DA:") and current is not None:
            number, count, *_ = line[3:].split(",")
            n, c = int(number), int(count)
            files[current][n] = max(files[current].get(n, 0), c)
        elif line == "end_of_record":
            current = None
    return files


def line_observation(scope, counts):
    start, end = scope["start_line"], scope["end_line"]
    values = [c for n, c in counts.items() if start <= n <= end]
    if not values:
        return None
    hit = sum(v > 0 for v in values)
    n = len(values)
    cc = complexity(scope)
    return {"lines": n, "covered_lines": hit, "line_coverage": hit/n,
            "crap_line_proxy": cc + cc**2 * (1 - hit/n)**3}


def report(root, metrics, profiles, lcovs):

    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    builds = {}
    for name, profile in profiles.items():
        doc = json.loads(profile.read_text())
        by_path = defaultdict(list)
        for data in doc["data"]:
            for f in data.get("functions", []):
                for filename in set(f["filenames"]):
                    if "/qant-src/src/" in filename:
                        by_path[filename.split("/qant-src/")[1]].append((filename, f))
        builds[name] = by_path
    lines = {k: line_counts(p) for k,p in lcovs.items()}
    rows = []
    parsed = []
    unparsed = []
    declarations_only = []
    for src in sorted((root / "src").rglob("*.rs")):
        path = str(src.relative_to(root))
        raw = src.read_bytes()
        source = raw.decode()
        mp = metrics / (path + ".json")
        if not mp.is_file():
            unparsed.append(path)
            continue
        tree = json.loads(mp.read_text())
        units = list(scopes(tree))
        if not units and re.search(r"\bfn\s+\w+", source):
            if path.endswith("/backend_driver.rs") and "unsafe extern \"C\"" in source:
                declarations_only.append(path)
            else:
                unparsed.append(path)
            continue
        parsed.append(path)
        # Exact revision has conventional trailing test modules; treat the
        # complete source scope as tests, separate from production ranking.
        test_start = next((i for i, line in enumerate(source.splitlines(), 1)
                           if line.strip() == "#[cfg(test)]"), None)
        for s in units:
            obs = {}
            for name, build in builds.items():
                fs = build.get(path, [])
                filenames = {f[0] for f in fs}
                if len(filenames) == 1:
                    filename = next(iter(filenames))
                    ob = observe(s, [f[1] for f in fs], filename)
                    if ob is not None:
                        line = line_observation(s, lines[name].get(path, {}))
                        if line is not None:
                            ob.update(line)
                        obs[name] = ob
            vals = [o["crap_region_proxy"] for o in obs.values()]
            line_vals = [o["crap_line_proxy"] for o in obs.values() if "crap_line_proxy" in o]
            rows.append({"path": path, "name": s["name"], "start": s["start_line"],
                         "end": s["end_line"], "source_sha256": hashlib.sha256(raw).hexdigest(),
                         "scope": "test" if test_start and s["start_line"] >= test_start else "production",
                         "cc": complexity(s), "cognitive_rca": s["metrics"]["cognitive"]["sum"],
                         "observations": obs, "worst_observed": max(vals) if vals else None,
                         "best_observed": min(vals) if vals else None,
                         "best_line": min(line_vals) if line_vals else None,
                         "worst_line": max(line_vals) if line_vals else None})
    return {"source_revision": revision, "metric": "RCA lexical decision count + LLVM region CRAP proxy",
            "profiles": {k: hashlib.sha256(p.read_bytes()).hexdigest() for k,p in profiles.items()},
            "lcov_profiles": {k: hashlib.sha256(p.read_bytes()).hexdigest() for k,p in lcovs.items()},
            "parsed_files": parsed, "declarations_only": declarations_only,
            "unparsed_files": unparsed, "rows": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--metrics", type=Path, required=True)
    p.add_argument("--profile", action="append", required=True, help="name=path")
    p.add_argument("--lcov", action="append", required=True, help="name=path")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    profiles = {k: Path(v) for k,v in (s.split("=", 1) for s in a.profile)}
    lcovs = {k: Path(v) for k,v in (s.split("=", 1) for s in a.lcov)}
    if profiles.keys() != lcovs.keys():
        p.error("LLVM and LCOV build names must match")
    result = report(a.root, a.metrics, profiles, lcovs)
    a.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
