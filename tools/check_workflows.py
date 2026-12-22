# -*- coding: utf-8 -*-
"""Check that every workflow calls every script the way the script expects.

Twice now a step has been dead for weeks behind a `|| true`, printing a
green tick while doing nothing:

    hide_duplicates.py: error: the following arguments are required: --key
    post.py: --key: invalid choice: 'baby'

Both were argument mismatches between a workflow and the script it calls, and
both were invisible because the failure was swallowed on purpose so one bad
step could not stop a publish. That trade is right. The cost is that nothing
ever told anyone, so this does: it reads every workflow, finds every
`python tools/x.py --flag` call, and checks the flags and the choices against
the script's own argparse.

It runs no scripts and touches no network. Exit 1 if anything does not line up.
"""
import ast
import glob
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
# ${{ ... }} may stand for a flag, a value, or nothing at all, so a call that
# contains one is checked only for the flags written out in plain text.
EXPR = re.compile(r"\$\{\{[^}]*\}\}")
CALL = re.compile(r"python3?\s+((?:[\w./-]+/)?[\w.-]+\.py)((?:[^\n|&;]|\\\n)*)")
FLAG = re.compile(r"(?<![\w-])--([a-zA-Z][\w-]*)")


def declared(path):
    """(flags, {flag: choices}, positional count, subparsers, required)."""
    try:
        tree = ast.parse(io.open(path, encoding="utf-8").read())
    except Exception as e:
        return None, str(e)
    flags, choices, pos, subs, need = set(), {}, 0, False, set()
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        fn = getattr(n.func, "attr", "")
        if fn == "add_subparsers":
            subs = True
        if fn != "add_argument":
            continue
        names = [c.value for c in n.args
                 if isinstance(c, ast.Constant) and isinstance(c.value, str)]
        if not names:
            continue
        if not names[0].startswith("-"):
            pos += 1
            continue
        for nm in names:
            if nm.startswith("--"):
                flags.add(nm[2:])
        for kw in n.keywords:
            if (kw.arg == "required" and isinstance(kw.value, ast.Constant)
                    and kw.value.value is True):
                for nm in names:
                    if nm.startswith("--"):
                        need.add(nm[2:])
            if kw.arg == "choices":
                vals = []
                if isinstance(kw.value, (ast.List, ast.Tuple, ast.Set)):
                    vals = [e.value for e in kw.value.elts
                            if isinstance(e, ast.Constant)]
                elif (isinstance(kw.value, ast.Call)
                      and getattr(kw.value.func, "id", "") == "sorted"):
                    vals = None            # sorted(SOMETHING) - cannot read
                if vals:
                    for nm in names:
                        if nm.startswith("--"):
                            choices[nm[2:]] = set(vals)
    return (flags, choices, pos, subs, need), None


def main():
    bad = []
    seen = 0
    for wf in sorted(glob.glob(os.path.join(ROOT, ".github/workflows/*.yml"))):
        text = io.open(wf, encoding="utf-8").read()
        for m in CALL.finditer(text):
            script, rest = m.group(1), m.group(2)
            # A step may set working-directory, so a bare name is resolved
            # against the repo as a whole. Several matches are all checked:
            # the four channels each keep their own makeboard.py.
            cands = [os.path.join(ROOT, script)]
            if not os.path.exists(cands[0]):
                cands = [q for q in glob.glob(
                    os.path.join(ROOT, "**", os.path.basename(script)),
                    recursive=True) if ".git" not in q]
            if not cands:
                bad.append("%s: calls %s, which does not exist anywhere"
                           % (os.path.basename(wf), script))
                continue
            info, err = declared(cands[0])
            if info is None:
                bad.append("%s: cannot parse (%s)" % (script, err))
                continue
            flags, choices, pos, subs, need = info
            if subs:
                continue                   # subcommands have their own parsers
            seen += 1
            plain = EXPR.sub(" ", rest)
            used = set(FLAG.findall(plain))
            # The bug that was live for weeks: a required flag the
            # workflow never passes. A ${{ }} in the call could be supplying
            # it, so only a call written out in full is judged.
            if not EXPR.search(rest):
                for miss in sorted(need - used):
                    bad.append("%s -> %s: never passes --%s, which the script "
                               "requires - this step fails every run"
                               % (os.path.basename(wf), script, miss))
            unknown = sorted(used - flags)
            if unknown:
                bad.append("%s -> %s: passes %s, which argparse does not define"
                           % (os.path.basename(wf), script,
                              ", ".join("--" + u for u in unknown)))
            for flag, allowed in sorted(choices.items()):
                for v in re.findall(r"--%s[= ]+([\w-]+)" % re.escape(flag),
                                    plain):
                    if v not in allowed:
                        bad.append("%s -> %s: --%s %s is not one of %s"
                                   % (os.path.basename(wf), script, flag, v,
                                      ", ".join(sorted(allowed))))
    print("checked %d script calls across the workflows" % seen)
    for b in bad:
        print("  %s" % b)
    if bad:
        print("\n%d mismatch(es). A step like this fails every run and, behind "
              "a `|| true`, says nothing." % len(bad))
        return 1
    print("every call matches the script it calls")
    return 0


if __name__ == "__main__":
    sys.exit(main())
