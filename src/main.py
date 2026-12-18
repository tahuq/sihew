"""sihew: collate count.

Groups locale identifiers by how they sort and counts each group. Reads one
locale per line and reports normalisation, script, duplicate and fallback
problems along the way.

>>> norm("sv_SE.UTF-8")
'sv-SE'
>>> collation("sv-SE"), collation("en-US"), collation("tr")
('sv', 'root', 'tr')
>>> findings(["sv_SE", "sv", "en-US"])[0][:2]
('FIXABLE', 'BCP 47 tags use hyphens while POSIX locales use underscores: sv_SE -> sv-SE')
>>> [f[0] for f in findings(["en-GB"])]
['WARN']
>>> [f[0] for f in findings(["de-DE", "de_DE"])]
['WARN', 'WARN']
>>> [f[0] for f in findings(["zh-CN", "zh"])]
['WARN', 'WARN']
>>> run([])
2
"""
import json
import re
import sys
from collections import Counter

VERSION = "0.3.6"

TAILORED = {"sv": "a-ring and a/o-umlaut sort after z", "fi": "a-ring and a/o-umlaut sort after z",
            "da": "ae, o-slash and a-ring sort after z", "nb": "ae, o-slash and a-ring sort after z",
            "no": "ae, o-slash and a-ring sort after z", "tr": "dotless i is a separate letter",
            "pl": "ogonek and acute letters follow their base letters", "cs": "ch sorts after h",
            "sk": "ch sorts after h", "es": "n-tilde is a separate letter", "hu": "digraphs such as cs and gy are letters",
            "lt": "y sorts between i and k", "et": "z follows s and w follows v"}
DECIMAL_COMMA = set("sv fi da nb no tr pl cs sk es hu lt et de fr it pt nl ru uk".split())


def norm(tag):
    parts = re.split(r"[.@]", tag.strip(), maxsplit=1)[0].replace("_", "-").split("-")
    return "-".join([parts[0].lower()] + [p.title() if len(p) == 4 else p.upper() if len(p) == 2 else p for p in parts[1:]])


def collation(tag):
    lang = tag.split("-")[0]
    return lang if lang in TAILORED else "root"


def findings(raw):
    """Return [(level, message, fixed_tag, collation_group)] for a list of raw locale strings."""
    tags = [norm(r) for r in raw]
    seen, out = {}, []
    for i, (r, t) in enumerate(zip(raw, tags)):
        r = r.strip()
        group = collation(t)
        if not re.fullmatch(r"[a-z]{2,3}(-[A-Z][a-z]{3})?(-([A-Z]{2}|\d{3}))?", t):
            out.append(("WARN", "%s is not a well-formed language[-script][-region] tag" % r, r, None))
            continue
        parts = t.split("-")
        dec = "comma" if parts[0] in DECIMAL_COMMA else "point"
        how = "tailored (%s)" % TAILORED[group] if group != "root" else "root order"
        fallback = [("-".join(parts[:k])) for k in range(len(parts), 0, -1)]
        base = "%s: collation %s, decimal %s, fallback %s" % (t, how, dec, " > ".join(fallback))
        if t in seen:
            out.append(("WARN", "%s repeats locale %d after normalising" % (r, seen[t]), t, group))
        elif parts[0] == "zh" and not re.search(r"-(Hans|Hant)", t):
            out.append(("WARN", "script subtags like zh-Hant matter more than region for Chinese: %s" % t, t, group))
        elif len(parts) > 1 and parts[0] not in tags:
            out.append(("WARN", "fallback chains decide what a user sees when a translation is missing: no %s entry, %s falls to root" % (parts[0], t), t, group))
        elif t != r:
            out.append(("FIXABLE", "BCP 47 tags use hyphens while POSIX locales use underscores: %s -> %s" % (r, t), t, group))
        else:
            out.append(("OK", base, t, group))
        seen.setdefault(t, i + 1)
    return out


def run(argv):
    """Check the inputs named in argv and return an exit code."""
    first, stop, quiet, as_json, stdin, apply = None, False, False, False, False, False
    files, i = [], 0
    while i < len(argv):
        a = argv[i]
        if a == "--first":
            i += 1
            if i >= len(argv) or not argv[i].isdigit() or int(argv[i]) < 1:
                print("sihew: --first needs a positive integer", file=sys.stderr)
                return 2
            first = int(argv[i])
        elif a == "--stop":
            stop = True
        elif a == "--no-output":
            quiet = True
        elif a == "--json":
            as_json = True
        elif a == "--apply":
            apply = True
        elif a == "-":
            stdin = True
        elif a.startswith("--"):
            print("sihew: unknown option " + a, file=sys.stderr)
            return 2
        else:
            files.append(a)
        i += 1
    if not files and not stdin:
        print("usage: sihew FILE", file=sys.stderr)
        return 2
    raw = []
    try:
        fh = sys.stdin if stdin else open(files[0], encoding="utf-8")
        for line in fh:
            if line.strip() and not line.startswith("#"):
                raw.append(line)
                if first and len(raw) >= first:
                    break
    except (OSError, UnicodeDecodeError):
        print("sihew: cannot read " + ("stdin" if stdin else files[0]), file=sys.stderr)
        return 2
    res = findings(raw)
    if stop:
        k = next((j for j, r in enumerate(res) if r[0] != "OK"), None)
        res = res[:k + 1] if k is not None else res
    counts = Counter(r[3] for r in res if r[3])
    rows = [{"locale": n, "level": lv, "message": msg} for n, (lv, msg, _, _) in enumerate(res, 1)]
    if counts:
        tail = ", ".join("%s %d" % kv for kv in sorted(counts.items(), key=lambda kv: (kv[0] != "root", kv[0])))
        rows.append({"locale": "all", "level": "OK", "message": "collation groups: " + tail})
    if not quiet:
        if as_json:
            print(json.dumps(rows, indent=2))
        else:
            for r in rows:
                print("[%s] sihew locale=%s %s" % (r["level"], r["locale"], r["message"]))
    if apply:
        data = "".join(r[2] + "\n" for r in res)
        if stdin:
            sys.stdout.write(data)
        else:
            with open(files[0] + ".fixed", "w", encoding="utf-8") as f:
                f.write(data)
    return 1 if any(r["level"] != "OK" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
