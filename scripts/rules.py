"""Deterministic catalogue and candidate builder. All inputs are data only."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, "duplicate JSON key")
        result[k] = v
    return result


def read(path):
    require(not path.is_symlink() and path.is_file(), f"missing or unsafe file {path.name}")
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def encode(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def semantic(rule):
    return sha(json.dumps(rule, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode())


def version(raw):
    require(isinstance(raw, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", raw), "invalid version")
    parts = list(map(int, raw.split(".")))
    while parts and not parts[-1]:
        parts.pop()
    return tuple(parts)


def named(rows):
    result = {}
    folded = set()
    for row in rows:
        name = row["name"]
        require(re.fullmatch(r"[\w-]+", name) and name.casefold() not in folded | {"index", "package"},
                "invalid or duplicate name")
        folded.add(name.casefold())
        version(row["version"])
        result[name] = row
    return result


def validate(rule, name):
    require(rule["name"] == name and rule["baseURL"].startswith(("https://", "http://")), name + ": identity")
    version(rule["version"])
    for stage, fields in [("search", ["searchURL", "searchList", "searchResult"]), ("chapter", ["chapterResult"])]:
        mode = rule.get(stage + "Mode") or "xpath"
        require(mode in ("api", "xpath"), name + ": unknown mode")
        if mode == "api":
            require(rule[stage + "ApiConfig"]["request"]["url"].strip(), name + ": incomplete API")
        else:
            require(all(rule[k].strip() for k in fields), name + ": incomplete XPath")


def build(root, tracked, changes):
    named(tracked)
    rows = []
    for track in tracked:
        name = track["name"]
        file = root / (name + ".json")
        rule = changes[name] if name in changes else read(file)
        validate(rule, name)
        require(semantic(rule) == track["local"], name + ": local fork requires review")
        raw = encode(rule) if name in changes else file.read_bytes()
        rows.append(dict(name=name, version=rule["version"], useNativePlayer=rule.get("useNativePlayer") is not False,
                         author=str(rule.get("author") or ""), lastUpdate=track["lastUpdate"], sha256=sha(raw)))
    return encode(rows)


def prepare(root, upstream, commit, timestamp, selected):
    require(re.fullmatch("[a-f0-9]{40}", commit), "invalid revision")
    license_file = upstream / "LICENSE"
    require(not license_file.is_symlink() and license_file.read_bytes().strip() == (root/"LICENSE.upstream").read_bytes().strip(),
            "license changed")
    tracked = read(root/"scripts/tracked.json")
    old = named(tracked)
    remote = named(read(upstream/"index.json"))
    require(selected and len(selected) == len(set(selected)), "specify unique rule names")
    require(set(selected) <= set(remote), "selected rule missing or renamed")
    build(root, tracked, {})
    changed = {}
    for name in selected:
        item = remote[name]
        rule = read(upstream/(name+".json"))
        require(item["version"] == rule["version"] and rule["name"] == name, name + ": stale index")
        digest = semantic(rule)
        current = old.get(name)
        if current:
            if digest == current["accepted"]:
                continue
            require(current["local"] == current["accepted"], name + ": custom patch")
            require(version(item["version"]) > version(current["version"]), name + ": conflict or downgrade")
        else:
            current = {}
            tracked.append(current)
        validate(rule, name)
        current.update(name=name, upstream=commit, accepted=digest, local=digest,
                       version=item["version"], lastUpdate=timestamp)
        changed[name] = rule
    index = build(root, tracked, changed)
    # Check all destinations before modifying the local candidate.
    for name in changed:
        dest = root / (name + ".json")
        require(not dest.is_symlink() and (name in old or not dest.exists()), "unsafe or untracked destination")
    for name, rule in changed.items():
        target = root/(name+".json")
        require(not target.is_symlink(), "unsafe destination")
        target.write_bytes(encode(rule))
    (root/"scripts/tracked.json").write_bytes(encode(tracked))
    (root/"index.json").write_bytes(index)
    return list(changed)


def remove_rules(root, selected):
    tracked = read(root/"scripts/tracked.json")
    old = named(tracked)
    require(selected and len(selected) == len(set(selected)), "specify unique rule names")
    require(set(selected) <= set(old), "selected rule missing from tracked")
    build(root, tracked, {})
    remaining = [row for row in tracked if row["name"] not in selected]
    index = build(root, remaining, {})
    for name in selected:
        target = root / (name + ".json")
        require(not target.is_symlink() and target.is_file(), "unsafe destination")
        target.unlink()
    (root/"scripts/tracked.json").write_bytes(encode(remaining))
    (root/"index.json").write_bytes(index)
    return list(selected)


def check(root, base=None):
    tracked = read(root/"scripts/tracked.json")
    names = named(tracked)
    require({p.stem for p in root.glob("*.json")} == set(names) | {"index"}, "untracked rule")
    require(build(root, tracked, {}) == (root/"index.json").read_bytes(), "index drift")
    if base is None:
        return
    original = named(read(base/"index.json"))
    kept = [n for n in original if n in names]
    removed = [n for n in original if n not in names]
    require(list(names)[:len(kept)] == kept, "cannot reorder existing rules")
    for name in removed:
        old_rule = read(base/(name+".json"))
        proof = read(root/"evidence"/(name+".json"))
        require(proof.get("action") == "remove" and proof.get("digest") == semantic(old_rule),
                f"{name}: missing or obsolete removal evidence")
        for key in ["date", "region", "client", "authorization", "reason"]:
            require(isinstance(proof.get(key), str) and proof[key].strip(), f"{name}: missing {key} evidence")
    new_count = len(names) - len(kept)
    require(new_count != 1, "expansion requires multiple independent additions")
    sites = set()
    for name, entry in names.items():
        rule = read(root/(name+".json"))
        site = rule["baseURL"].rstrip("/").casefold()
        if name in original and read(base/(name+".json")) == rule:
            sites.add(site)
            continue
        validate(rule, name)
        if name in original:
            require(version(rule["version"]) > version(original[name]["version"]), "version must increase")
        else:
            require(site not in sites, "duplicate site")
        sites.add(site)
        proof = read(root/"evidence"/(name+".json"))
        require(proof["digest"] == semantic(rule) and proof["upstream"] == entry["upstream"], "obsolete evidence")
        for key in ["date", "region", "client", "authorization", "search", "empty", "episode", "route", "firstFrame"]:
            require(isinstance(proof.get(key), str) and proof[key].strip(), f"{name}: missing {key} evidence")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--base", type=Path)
    cli.add_argument("--upstream", type=Path)
    cli.add_argument("--select", nargs="+")
    cli.add_argument("--remove", nargs="+")
    opts = cli.parse_args()
    root = Path.cwd()
    require(bool(opts.upstream) == bool(opts.select), "--upstream requires explicit --select names")
    require(not (opts.remove and opts.upstream), "cannot combine --remove and --upstream")
    if opts.remove:
        print("Removed", remove_rules(root, opts.remove))
    elif opts.upstream:
        def git(*args):
            return subprocess.check_output(["git", "-C", str(opts.upstream), *args], text=True).strip()
        require(not git("status", "--porcelain"), "dirty upstream")
        print("Candidates", prepare(root, opts.upstream, git("rev-parse", "HEAD"),
                                    int(git("show", "-s", "--format=%ct"))*1000, opts.select))
    else:
        check(root, opts.base)
