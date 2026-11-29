#!/usr/bin/env python3
"""
Deterministic skill selector for the feature-ladder plugin.

Given ONE task (the router's role, kind, files in scope, task text, flags), it
decides exactly which skills the worker gets, using rules in skill-rules.json.
Same task + same rules + same installed skills -> same skills, every time.
No model is consulted.

Usage
  python3 select_skills.py '<task json>'            selection as JSON
  python3 select_skills.py --inject '<task json>'   markdown block with the skills' full text
  python3 select_skills.py --inject --out PATH '<task json>'
                                                    write that block to PATH and print only the
                                                    short "Skills" line for the Task Card
  python3 select_skills.py --file task.json [--inject] [--out PATH]
  python3 select_skills.py --mcp-out PATH '<task json>'
                                                    also pick the task's MCP servers (mcp_rules, at most
                                                    max_mcp, only servers configured in .mcp.json or
                                                    ~/.claude.json); write {"servers": [names]} to PATH
                                                    and print the server names, never their config
  python3 select_skills.py --list                   every resolvable skill + rule problems
  python3 select_skills.py --scan [--out PATH] [--check]
                                                    rescan every installed skill into a catalog
                                                    (default ~/.claude/feature-ladder/skill-catalog.json)
                                                    and report: rules whose skill is not installed,
                                                    installed skills no rule reaches, and what was
                                                    added, removed or edited since the last scan.
                                                    --check writes nothing and exits 1 on any of
                                                    the first or the last.

--out is the normal way to use the selector from a coordinator: the skill text
(up to max_chars) goes straight to a file the worker reads, so it never passes
through the coordinator's context or its output. The printed line names the
file by its absolute path (workers in a git worktree have a different cwd).

Task fields (all optional)
  role     router role or agent name: mechanic, evidence-collector, implementer,
           senior-implementer, domain-expert, domain-expert-high, deep-verifier, ...
  kind     code | docs | fixture | check | research | analysis
  paths    files/dirs in the card's Scope; rule globs match these
  text     the card's goal + description; rule keywords match this
  flags    router booleans, e.g. {"security": true, "persistence": true}
  add      skill names the coordinator adds explicitly (logged as such)
  exclude  skill names to drop

Budgets: at most max_skills skills and max_chars characters of skill text per
task; max_chars_by_role (keyed by router role) overrides max_chars for that
role, so a mechanic gets no skill text and a senior implementer gets more than
an implementer. Anything cut is reported, never silently included.

Rules are merged from, in order (later wins on the same rule id):
  1. <plugin>/skills/skill-selector/skill-rules.json   (shipped defaults)
  2. ~/.claude/feature-ladder/skill-rules.json          (your personal rules)
  3. <repo>/.feature-ladder/skill-rules.json            (per-project rules)
"Project" means the cwd and its parents up to the repository root (the folder
holding .git), never the home folder or anything above it: a rules file or a
.claude/skills folder there is personal, not this project's.

A rule whose `when` or `unless` names a group that does not exist (a typo such
as "keyword") is broken: it is never applied, and --list names it.

Exit 0 on success, 2 on bad arguments or an unreadable task or rules file.
"""
import fnmatch
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
SKILL_DIR = HERE.parents[1]                 # .../skills/skill-selector
PLUGIN_ROOT = HERE.parents[3]               # .../feature-ladder
PLUGIN_NAME = "model-router"
GROUPS = ("roles", "kinds", "globs", "keywords", "all_keywords", "flags")
HEAD_CHARS = 4096                           # a SKILL.md frontmatter normally ends well inside this

sys.path.insert(0, str(HERE.parents[2] / "orchestration-ladder" / "scripts"))
import ladder_state  # noqa: E402


class UsageError(ValueError):
    """Bad arguments or an unreadable task/rules file: printed, exit 2."""


# ---------------------------------------------------------------- rules ----
def _project_dirs():
    """The cwd and its parents up to the repository root (the folder holding
    .git), nearest first. The home folder and everything above it are never
    part of a project."""
    home = Path.home().resolve()
    out = []
    d = Path.cwd().resolve()
    for p in [d, *d.parents]:
        if p == home:
            break
        out.append(p)
        if (p / ".git").exists():
            break
    return out


def _project_rules_file():
    dirs = _project_dirs()
    for p in dirs:
        f = p / ".feature-ladder" / "skill-rules.json"
        if f.is_file():
            return f
    # A linked worktree keeps its .git as a file; the run state (and the rules
    # beside it) live in the main checkout.
    if dirs and (dirs[-1] / ".git").is_file():
        f = ladder_state.state_dir(ladder_state.state_root(dirs[-1])) / "skill-rules.json"
        if f.is_file():
            return f
    return None


def _rule_sources():
    return [SKILL_DIR / "skill-rules.json",
            Path.home() / ".claude" / "feature-ladder" / "skill-rules.json",
            _project_rules_file()]


def load_mcp_rules():
    """(max_mcp, mcp_rules) merged from the same three files as the skill rules
    (later wins on the same rule id; `disable` drops ids here too)."""
    max_mcp, rules = 0, []
    for f in _rule_sources():
        if not f or not Path(f).is_file():
            continue
        try:
            data = json.loads(Path(f).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue    # load_rules reports an unreadable file
        if not isinstance(data, dict):
            continue
        if "max_mcp" in data:
            try:
                max_mcp = int(data["max_mcp"])
            except (TypeError, ValueError):
                pass    # not a number: keep the earlier value (the default is 0)
        disable = data.get("disable", [])
        for rid in disable if isinstance(disable, list) else []:
            rules = [r for r in rules if r.get("id") != rid]
        found = data.get("mcp_rules", [])
        for r in found if isinstance(found, list) else []:
            if not isinstance(r, dict):
                continue
            idx = next((i for i, x in enumerate(rules) if x.get("id") and x.get("id") == r.get("id")), None)
            if idx is None:
                rules.append(r)
            else:
                rules[idx] = r
    return max_mcp, rules


def load_rules():
    sources = _rule_sources()
    settings = {"max_skills": 3, "max_chars": 20000, "max_chars_by_role": {}}
    rules, used = [], []
    for f in sources:
        if not f or not Path(f).is_file():
            continue
        try:
            data = json.loads(Path(f).read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict):
                raise ValueError("it must hold a JSON object")
        except (OSError, ValueError) as e:
            raise UsageError(f"cannot read the rules file {f}: {e}") from e
        used.append(str(f))
        for k in ("max_skills", "max_chars"):
            if k in data:
                settings[k] = int(data[k])
        for role, v in (data.get("max_chars_by_role") or {}).items():
            settings["max_chars_by_role"][str(role).lower()] = int(v)
        for rid in data.get("disable", []):
            rules = [r for r in rules if r.get("id") != rid]
        for r in data.get("rules", []):
            r = dict(r, _source=str(f))
            idx = next((i for i, x in enumerate(rules) if x.get("id") and x.get("id") == r.get("id")), None)
            if idx is None:
                rules.append(r)
            else:
                rules[idx] = r
    return settings, rules, used


# ------------------------------------------------------------ inventory ----
def _parse_meta(lines):
    """Top-level `key: value` pairs of a SKILL.md frontmatter. A YAML block
    scalar (`>`, `|`, with or without `-`/`+`) or a value continued on indented
    lines is folded into one line, so a multi-line description is read whole."""
    meta, key = {}, None
    for line in lines:
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", line)
        if m:
            key, val = m.group(1), m.group(2).strip()
            meta[key] = "" if re.fullmatch(r"[>|][+-]?\d*", val) else val
        elif key is not None and line[:1] in (" ", "\t") and line.strip():
            meta[key] = (meta[key] + " " + line.strip()).strip()
        elif line.strip() and not line.lstrip().startswith("#"):
            key = None
    return {k: v.strip().strip("'\"") for k, v in meta.items()}


def _split(text):
    """(frontmatter lines or None, index of the first body line)."""
    if text.startswith("---"):
        parts = text.split("\n")
        for i in range(1, len(parts)):
            if parts[i].strip() == "---":
                return parts, i
    return None, 0


def _frontmatter(path):
    """(meta, body) of a SKILL.md. A leading BOM is ignored."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return {}, ""
    parts, end = _split(text)
    if parts is None:
        return {}, text
    return _parse_meta(parts[1:end]), "\n".join(parts[end + 1:]).lstrip("\n")


def _meta_only(path):
    """The frontmatter of a SKILL.md, reading only the head of the file. The
    inventory needs names, not bodies: the body of a skill is read only when
    the skill is selected (or catalogued)."""
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            head = fh.read(HEAD_CHARS)
            if not head.startswith("---"):
                return {}
            parts, end = _split(head)
            # The closing line counts only if a line follows it: a head cut
            # mid-line could end in "---" by accident.
            if parts is None or end >= len(parts) - 1:
                parts, end = _split(head + fh.read())
    except OSError:
        return {}
    return _parse_meta(parts[1:end]) if parts is not None else {}


def _skill_files(root, depth=3):
    root = Path(root)
    if not root.is_dir():
        return []
    out = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=True):
        rel = Path(dirpath).relative_to(root).parts
        if len(rel) >= depth:
            dirnames[:] = []          # do not descend further
        if "SKILL.md" in filenames and len(rel) <= depth:
            out.append(Path(dirpath) / "SKILL.md")
    return sorted(out)


def _plugin_name(root):
    """The plugin's own name from its manifest (what Claude Code prefixes its
    skills with), or None."""
    try:
        data = json.loads((Path(root) / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8-sig"))
        return str(data.get("name") or "").strip() or None
    except (ValueError, OSError, AttributeError):
        return None


def inventory_entries():
    """[(name, path of SKILL.md, source)] in a fixed order; the first entry for
    a name wins. Precedence: personal > project > plugins. Sources: personal,
    account (synced from the Claude account), project, plugin:<name>."""
    seen, out = set(), []

    def put(name, path, source):
        if name and name not in seen:
            seen.add(name)
            out.append((name, Path(path), source))

    home = Path.home() / ".claude"
    for f in _skill_files(home / "skills"):
        n = _meta_only(f).get("name") or f.parent.name
        synced = "synced" in f.relative_to(home / "skills").parts[:1]
        put(n, f, "account" if synced else "personal")
        if synced and ":" not in n:
            put(f"anthropic-skills:{n}", f, "account")   # how the Claude app lists synced account skills

    for p in _project_dirs():   # never the home folder: its skills are the personal ones above
        for f in _skill_files(p / ".claude" / "skills"):
            put(_meta_only(f).get("name") or f.parent.name, f, "project")

    def plugin_skills(root, *plugins):
        """One walk of the plugin's skills; each skill answers to every name given."""
        plugins = [p for p in dict.fromkeys(plugins) if p]
        for f in _skill_files(Path(root) / "skills", depth=1):
            n = _meta_only(f).get("name") or f.parent.name
            for plugin in plugins:
                put(n if ":" in n else f"{plugin}:{n}", f, f"plugin:{plugin}")

    plugin_skills(PLUGIN_ROOT, PLUGIN_NAME, "feature-ladder")   # feature-ladder: the legacy prefix
    ip = home / "plugins" / "installed_plugins.json"
    if ip.is_file():
        try:
            data = json.loads(ip.read_text(encoding="utf-8-sig"))
            for key in sorted(data.get("plugins", {})):
                entries = data["plugins"][key]
                entry = entries[0] if isinstance(entries, list) and entries else entries
                path = (entry or {}).get("installPath")
                if path:
                    # Both names resolve: the marketplace key (data-agent-kit) and the
                    # manifest name Claude Code shows the skills under (dak).
                    plugin_skills(path, key.split("@")[0], _plugin_name(path))
        except (ValueError, OSError, AttributeError):
            pass

    # Claude app (cloud) layout: ~/.claude/plugins/synced/<bucket>/<plugin-dir>/
    synced = home / "plugins" / "synced"
    if synced.is_dir():
        for manifest in sorted(synced.glob("*/*/.claude-plugin/plugin.json")):
            pname = _plugin_name(manifest.parent.parent)
            if pname:
                plugin_skills(manifest.parent.parent, pname)
    return out


def inventory():
    """name -> path of SKILL.md (see inventory_entries for the precedence)."""
    return {name: path for name, path, _ in inventory_entries()}


# ----------------------------------------------------------------- scan ----
CATALOG = Path.home() / ".claude" / "feature-ladder" / "skill-catalog.json"


def build_catalog(entries, rules):
    """Every installed skill, one record per SKILL.md file, in name order.
    Same installed skills + same rules -> the same catalog, byte for byte
    (no timestamps; the digest leaves machine paths out)."""
    by_path = {}
    for name, path, source in entries:
        by_path.setdefault(str(path), {"names": [], "source": source})["names"].append(name)
    ruled = {}
    for i, r in enumerate(rules):
        if _valid(r):
            ruled.setdefault(r["skill"], []).append(str(r.get("id", i)))
    known = {name for name, _, _ in entries}
    skills = []
    for path, e in by_path.items():
        meta, body = _frontmatter(path)
        ids = sorted({i for n in e["names"] for i in ruled.get(n, [])})
        skills.append({"name": e["names"][0], "aliases": e["names"][1:], "source": e["source"],
                       "path": path, "chars": len(body),
                       "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()[:16],
                       "description": " ".join((meta.get("description") or "").split())[:200],
                       "rules": ids})
    skills.sort(key=lambda k: k["name"])
    missing = sorted(({"rule": i, "skill": sk} for sk, ids in ruled.items() if sk not in known for i in ids),
                     key=lambda m: (m["skill"], m["rule"]))
    digest = hashlib.sha256(json.dumps(
        [[k["name"], k["aliases"], k["chars"], k["sha256"]] for k in skills]).encode("utf-8")).hexdigest()[:16]
    return {"version": 1, "digest": digest, "count": len(skills), "skills": skills,
            "rules_missing_skill": missing,
            "unreached": [k["name"] for k in skills if not k["rules"]]}


def catalog_changes(old, new):
    """What differs between two catalogs: skills added, removed, or edited."""
    a = {k["name"]: k["sha256"] for k in (old or {}).get("skills", [])}
    b = {k["name"]: k["sha256"] for k in new["skills"]}
    return {"added": sorted(set(b) - set(a)), "removed": sorted(set(a) - set(b)),
            "changed": sorted(n for n in set(a) & set(b) if a[n] != b[n])}


def scan(rules, used, out=None, check=False):
    """Rescan and report. Returns (report dict, exit code)."""
    out = Path(out).expanduser() if out else CATALOG
    cat = build_catalog(inventory_entries(), rules)
    try:
        old = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else None
    except (ValueError, OSError):
        old = None
    changes = catalog_changes(old, cat) if old else None
    drift = bool(changes and any(changes.values()))
    if not check:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(cat, indent=1) + "\n", encoding="utf-8")
        _ignore_in_feature_ladder(out)
    report = {"catalog": str(out), "written": not check, "digest": cat["digest"], "skills": cat["count"],
              "names": sum(1 + len(k["aliases"]) for k in cat["skills"]), "rule_files": used,
              "rules_missing_skill": cat["rules_missing_skill"],
              "unreached_count": len(cat["unreached"]), "unreached": cat["unreached"],
              "since_last_scan": changes if old else "no earlier catalog"}
    return report, (1 if check and (cat["rules_missing_skill"] or drift or old is None) else 0)


# -------------------------------------------------------------- matching ---
def _norm_paths(paths):
    return [str(p).replace("\\", "/").lower() for p in (paths or [])]


def _kw(text, kw):
    return re.search(r"(?<![a-z0-9])" + re.escape(kw.lower()) + r"(?![a-z0-9])", text) is not None


def _cond(spec, task):
    """True if every group present in spec matches (any-of within a group)."""
    role = str(task.get("role", "")).split(":")[-1].lower()
    kind = str(task.get("kind", "code")).lower()
    paths = _norm_paths(task.get("paths"))
    text = str(task.get("text", "")).lower()
    flags = task.get("flags") or {}
    why = []
    for g in GROUPS:
        vals = spec.get(g)
        if not vals:
            continue
        hit = None
        if g == "roles":
            hit = next((v for v in vals if v.lower() == role), None)
        elif g == "kinds":
            hit = next((v for v in vals if v.lower() == kind), None)
        elif g == "globs":
            for pat in vals:
                pl = pat.lower()
                m = next((p for p in paths if fnmatch.fnmatchcase(p, pl)
                          or fnmatch.fnmatchcase(p.rsplit("/", 1)[-1], pl)), None)
                if m:
                    hit = f"{pat} -> {m}"
                    break
        elif g == "keywords":
            hit = next((v for v in vals if _kw(text, v)), None)
        elif g == "all_keywords":
            hit = ",".join(vals) if all(_kw(text, v) for v in vals) else None
        elif g == "flags":
            hit = next((v for v in vals if flags.get(v)), None)
        if hit is None:
            return False, []
        why.append(f"{g[:-1] if g.endswith('s') else g}:{hit}")
    return True, why


def rule_problems(rule):
    """Why a rule cannot be applied ([] when it can). A group the selector does
    not know is a typo: applying the rule without it would either widen it
    (`when`) or cancel it on every task (`unless`), so the rule is refused."""
    out = []
    when = rule.get("when")
    if not rule.get("skill") or not isinstance(when, dict) or not any(when.get(g) for g in GROUPS):
        out.append("needs 'skill' and at least one 'when' group")
    for part in ("when", "unless"):
        spec = rule.get(part)
        if spec is None:
            continue
        if not isinstance(spec, dict):
            out.append(f"'{part}' must be an object of groups")
            continue
        for g in sorted(k for k in spec if k not in GROUPS):
            out.append(f"unknown group '{g}' in {part} (groups: {', '.join(GROUPS)})")
    return out


def _valid(rule):
    return not rule_problems(rule)


def budget(task, settings):
    """Character budget for this task's role: max_chars_by_role wins over max_chars."""
    role = str(task.get("role", "")).split(":")[-1].lower()
    by_role = settings.get("max_chars_by_role") or {}
    return int(by_role.get(role, settings["max_chars"]))


def _cut(body, limit):
    """`body` cut to at most `limit` characters, never mid-line: at the last
    line break before a markdown heading (a line starting with '#') that fits,
    else at the last blank line that fits, else at the last line break that
    fits, else hard at `limit` (a single line longer than the budget)."""
    if len(body) <= limit:
        return body
    cuts = {"heading": None, "blank": None, "break": None}
    offset = 0
    for line in body.splitlines(keepends=True):
        if offset > limit:
            break
        if offset:      # a line starts here only after a line break: cutting at it is never mid-line
            cuts["heading" if line.startswith("#") else "blank" if not line.strip() else "break"] = offset
        offset += len(line)
    for cut in cuts.values():
        if cut is not None:
            return body[:cut]
    return body[:limit]


def select(task, settings, rules, inv):
    """`inv` is the inventory (name -> SKILL.md path) or a function returning
    it. The function is called only when a skill can actually be given: not
    when no rule matched, and not when the role's budget is 0."""
    max_chars = budget(task, settings)
    picked = {}  # skill -> (priority, order, reasons)
    for order, r in enumerate(rules):
        if not _valid(r):
            continue
        ok, why = _cond(r["when"], task)
        if not ok:
            continue
        if r.get("unless"):
            bad, _ = _cond(r["unless"], task)
            if bad:
                continue
        pri = int(r.get("priority", 50))
        cur = picked.get(r["skill"])
        if cur is None or pri > cur[0]:
            picked[r["skill"]] = (pri, order, [f"rule {r.get('id', order)}"] + why, r.get("group"))
    for n in task.get("add", []) or []:
        picked[n] = (1000, -1, ["added explicitly by coordinator"], None)
    for n in task.get("exclude", []) or []:
        picked.pop(n, None)

    ranked = sorted(picked.items(), key=lambda kv: (-kv[1][0], kv[1][1], kv[0]))
    if not ranked or max_chars <= 0:
        return {"skills": [], "unresolved": [], "total_chars": 0, "max_chars": max_chars, "settings": settings,
                "dropped": [{"skill": name, "reason": f"over max_chars for this role (budget {max_chars})"}
                            for name, _ in ranked]}
    if callable(inv):
        inv = inv()
    chosen, dropped, unresolved, total, groups, files = [], [], [], 0, set(), {}
    for name, (pri, _, why, group) in ranked:
        path = inv.get(name)
        if path is None:
            unresolved.append(name)
            continue
        if str(path) in files:   # two names for one SKILL.md (docx, anthropic-skills:docx)
            dropped.append({"skill": name, "reason": f"same file as {files[str(path)]}"})
            continue
        if group and group in groups:
            dropped.append({"skill": name, "reason": f"group '{group}' already filled"})
            continue
        _, body = _frontmatter(path)
        size = len(body)
        if len(chosen) >= settings["max_skills"]:
            dropped.append({"skill": name, "reason": "over max_skills"})
        elif not chosen and size > max_chars:
            # The first chosen skill is cut to the budget instead of dropped;
            # what is actually given is what later skills must fit beside.
            given = len(_cut(body, max_chars))
            total += given
            files[str(path)] = name
            if group:
                groups.add(group)
            chosen.append({"skill": name, "priority": pri, "chars": given, "truncated": True,
                           "path": str(path), "why": why})
        elif total + size > max_chars:
            dropped.append({"skill": name, "reason": f"over max_chars for this role ({size} chars, budget {max_chars})"})
        else:
            total += size
            files[str(path)] = name
            if group:
                groups.add(group)
            chosen.append({"skill": name, "priority": pri, "chars": size,
                           "path": str(path), "why": why})
    return {"skills": chosen, "dropped": dropped, "unresolved": unresolved,
            "total_chars": total, "max_chars": max_chars, "settings": settings}


def _mcp_valid(rule):
    when = rule.get("when")
    return bool(rule.get("server") and isinstance(when, dict)
                and any(when.get(g) for g in GROUPS) and all(k in GROUPS for k in when))


def select_mcp(task, settings, mcp_rules, configured):
    """MCP servers for one task, by the same conditions as skill rules. Highest
    priority first, one entry per server, at most settings['max_mcp']. A matching
    rule whose server is not in `configured` is reported, never chosen."""
    limit = int(settings.get("max_mcp", 0))
    best = {}   # server -> (priority, order, why, rule id)
    for order, r in enumerate(mcp_rules):
        if not _mcp_valid(r):
            continue
        ok, why = _cond(r["when"], task)
        if not ok:
            continue
        if r.get("unless"):
            bad, _ = _cond(r["unless"], task)
            if bad:
                continue
        pri = int(r.get("priority", 50))
        cur = best.get(r["server"])
        if cur is None or pri > cur[0]:
            best[r["server"]] = (pri, order, [f"rule {r.get('id', order)}"] + why, r.get("id", order))
    ranked = sorted(best.items(), key=lambda kv: (-kv[1][0], kv[1][1], kv[0]))
    servers, unconfigured = [], []
    for name, (pri, _, why, rid) in ranked:
        if name not in configured:
            unconfigured.append({"server": name, "rule": rid})
        elif len(servers) < limit:
            servers.append({"server": name, "priority": pri, "why": why})
    return {"servers": servers, "unconfigured": unconfigured}


def _read_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _servers(data):
    v = data.get("mcpServers") if isinstance(data, dict) else None
    return {str(k): c for k, c in v.items() if isinstance(c, dict)} if isinstance(v, dict) else {}


def configured_mcp(cwd):
    """name -> server config. Precedence: the project's .mcp.json, then
    ~/.claude.json projects[<cwd>].mcpServers, then its top-level mcpServers.
    An unreadable or malformed file counts as empty."""
    cwd = Path(cwd).resolve()
    user = _read_json(Path.home() / ".claude.json")
    projects = user.get("projects") if isinstance(user.get("projects"), dict) else {}
    out = _servers(user)
    for k in (str(cwd), str(cwd).replace("\\", "/")):
        out.update(_servers(projects.get(k) or {}))
    for d in [cwd, *cwd.parents]:
        f = d / ".mcp.json"
        if f.is_file():
            out.update(_servers(_read_json(f)))
            break
        if (d / ".git").exists():
            break
    return out


def write_mcp(mcp, configured, out):
    """Write {"servers": [names]} for the chosen servers to `out` and return the
    stdout block. Only names are written or printed: a server config can hold API
    keys, so the worker resolves the configs itself at launch."""
    out = Path(out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    names = [s["server"] for s in mcp["servers"]]
    out.write_text(json.dumps({"servers": names}, indent=2) + "\n", encoding="utf-8")
    _ignore_in_feature_ladder(out)
    text = "## MCP servers for this task\n"
    text += (f"{', '.join(names)} (names: {out.resolve()})\n" if names
             else "None. Work without MCP tools.\n")
    if mcp["unconfigured"]:
        text += f"Not configured on this machine: {', '.join(u['server'] for u in mcp['unconfigured'])}\n"
    return text


def inject(result):
    if not result["skills"]:
        return "## Skills for this task\nNone selected. Work from the task card alone.\n"
    out = ["## Skills for this task",
           "Selected deterministically by skill-selector. These are the only skills you "
           "have; the Skill tool is disabled. Files a skill mentions are relative to its "
           "base directory; open them with Read.", ""]
    for s in result["skills"]:
        _, body = _frontmatter(s["path"])
        out += [f"### Skill: {s['skill']}",
                f"Base directory: {Path(s['path']).parent}",
                f"Selected because: {'; '.join(s['why'])}", ""]
        if s.get("truncated"):
            # The same cut select() gave the budget: _cut at `chars` lands on
            # the boundary it picked, so no skill text is lost or repeated.
            out += [_cut(body, s["chars"]).rstrip(), "",
                    f"(Cut to fit this role's budget. The rest is in {s['path']}; "
                    "read it only if you need it.)", ""]
        else:
            out += [body.rstrip(), ""]
    return "\n".join(out) + "\n"


def write_out(result, out):
    """Write the inject block to `out`; return the short Task Card line.

    Nothing is written when no skill was selected. A file under a .feature-ladder
    folder is git-ignored there (same mechanism as the other run files)."""
    out = Path(out).expanduser()
    if not result["skills"]:
        return "## Skills for this task\nNone selected. Work from the task card alone.\n"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(inject(result), encoding="utf-8")
    _ignore_in_feature_ladder(out)
    names = ", ".join(s["skill"] for s in result["skills"])
    return ("## Skills for this task\n"
            f"Read `{out.resolve()}` before you start. It holds the only skills you have "
            f"({names}; {result['total_chars']:,} chars), selected deterministically by "
            "skill-selector. The Skill tool is disabled; if you need another skill, return "
            "`blocked` naming it.\n")


def _ignore_in_feature_ladder(path):
    """Keep a file written under a .feature-ladder folder out of git: the shared
    runtime list (ladder_state.GITIGNORE), plus this file if the list misses it."""
    path = path.resolve()
    for d in path.parents:
        if d.name == ".feature-ladder":
            ladder_state.ensure_gitignore(d.parent)
            try:
                parts = path.relative_to(d).parts
                entry = parts[0] + "/" if len(parts) > 1 else parts[0]
                gi = d / ".gitignore"
                lines = gi.read_text(encoding="utf-8").splitlines() if gi.is_file() else []
                if entry not in lines and not any(fnmatch.fnmatchcase(entry, line) for line in lines):
                    ladder_state.write_text(gi, "\n".join(lines + [entry]) + "\n")
            except OSError:
                pass
            return


def list_all(settings, rules, used, inv):
    print(f"Rule files: {', '.join(used) or 'none'}")
    print(f"Settings: {settings}")
    print(f"Resolvable skills ({len(inv)}):")
    for n in sorted(inv):
        print(f"  {n}")
    problems = []
    for i, r in enumerate(rules):
        broken = rule_problems(r)
        problems += [f"rule {r.get('id', i)}: {p}" for p in broken]
        if not broken and r["skill"] not in inv:
            problems.append(f"rule {r.get('id', i)}: skill '{r['skill']}' is not installed")
    print(f"Rule problems ({len(problems)}):")
    for p in problems:
        print(f"  {p}")


def _task(args):
    """The task object from the command line: '<json>' or --file PATH."""
    if not args:
        raise UsageError("no task given: pass '<task json>' or --file PATH (see --help)")
    try:
        if args[0] == "--file":
            if len(args) < 2:
                raise UsageError("--file needs a path")
            task = json.loads(Path(args[1]).read_text(encoding="utf-8-sig"))
        else:
            task = json.loads(args[0])
    except OSError as e:
        raise UsageError(f"cannot read the task file: {e}") from e
    except ValueError as e:
        if isinstance(e, UsageError):
            raise
        raise UsageError(f"the task is not valid JSON: {e}") from e
    if not isinstance(task, dict):
        raise UsageError("the task must be a JSON object")
    return task


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    try:
        return _main(argv)
    except UsageError as e:
        print(f"select_skills: {e}", file=sys.stderr)
        return 2


def _main(argv):
    settings, rules, used = load_rules()
    if argv[0] == "--list":
        list_all(settings, rules, used, inventory())
        return 0
    if argv[0] == "--scan":
        rest = argv[1:]
        out = rest[rest.index("--out") + 1] if "--out" in rest and rest.index("--out") + 1 < len(rest) else None
        report, code = scan(rules, used, out, "--check" in rest)
        print(json.dumps(report, indent=2))
        return code
    want_inject = "--inject" in argv
    out = None
    mcp_out = None
    args = []
    it = iter(argv)
    for a in it:
        if a == "--inject":
            continue
        if a == "--out":
            out = next(it, None)
            if not out:
                print("--out needs a path", file=sys.stderr)
                return 2
            continue
        if a == "--mcp-out":
            mcp_out = next(it, None)
            if not mcp_out:
                print("--mcp-out needs a path", file=sys.stderr)
                return 2
            continue
        args.append(a)
    # The inventory (a walk of every skills folder) is built only if a rule
    # matched and the role may receive skill text.
    task = _task(args)
    result = select(task, settings, rules, inventory)
    mcp = configured = None
    if mcp_out or not (out or want_inject):
        max_mcp, mcp_rules = load_mcp_rules()
        configured = configured_mcp(Path.cwd())
        mcp = select_mcp(task, dict(settings, max_mcp=max_mcp), mcp_rules, configured)
    if out:
        sys.stdout.write(write_out(result, out))
    elif want_inject:
        sys.stdout.write(inject(result))
    else:
        result["rule_files"] = used
        if mcp_out is None:
            result["mcp"] = mcp
        print(json.dumps(result, indent=2))
    if mcp_out:
        sys.stdout.write(write_mcp(mcp, configured, mcp_out))
    return 0


if __name__ == "__main__":
    ladder_state.utf8_stdio()
    sys.exit(main(sys.argv[1:]))
