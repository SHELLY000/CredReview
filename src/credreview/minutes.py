# SPDX-License-Identifier: MIT
"""Offline, read-only comparison of recorded motions and public vote evidence.

Only recorded yes/no votes enter the tally. A motion outcome is distinct from a
loan disposition. This is a research audit, not an implementation of quorum law.
"""
from collections import Counter, defaultdict
import csv
from datetime import date
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from . import __version__
from .core import tally

HERE = Path(__file__).resolve().parent
MOTIONS = ("motion_id", "body", "date", "locator", "kind", "reported", "basis",
           "listed", "yes", "no", "record_key", "area", "source_url")
BALLOTS = ("motion_id", "member", "state")
METRICS = ("match", "mismatch", "tie", "no_valid_votes", "no_counts", "no_vote", "missing_result")
KINDS = ("approve", "deny", "conditional", "notice", "transaction", "policy",
         "minutes", "appointment", "debt_action", "other")
BASIS = ("named", "counts", "unquantified", "none")
BUNDLED = HERE / "examples"


def _read(data, fields, file):
    reader = csv.reader(StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    try:
        if tuple(next(reader, ())) != fields:
            raise ValueError(f"{file}: unexpected header")
        for values in reader:
            if len(values) != len(fields):
                raise ValueError(f"{file} line {reader.line_num}: wrong field count")
            yield dict(zip(fields, values, strict=True))
    except csv.Error as exc:
        raise ValueError(f"{file} line {reader.line_num}: {exc}") from exc


def _identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value):
        raise ValueError("invalid identifier or locator")


def _number(value):
    if not re.fullmatch(r"0|[1-9][0-9]{0,5}", value):
        raise ValueError("a nonnegative integer of at most six digits is required")
    return int(value)


def _validate(r):
    for field in ("motion_id", "body", "locator"):
        _identifier(r[field])
    for field in ("record_key", "area"):
        if r[field]:
            _identifier(r[field])
    if date.fromisoformat(r["date"]).isoformat() != r["date"]:
        raise ValueError("expected YYYY-MM-DD")
    if r["kind"] not in KINDS or r["basis"] not in BASIS:
        raise ValueError("unknown kind or evidence basis")
    link = r["source_url"]
    if link:
        url = urlsplit(link)
        if (not link.startswith("https://") or not url.hostname or url.username is not None
                or not re.fullmatch(r"[A-Za-z0-9.-]+",url.netloc)
                or not re.fullmatch(r"[A-Za-z0-9._~:/?&=%#-]{1,512}", link)):
            raise ValueError("expected a public HTTPS locator or blank")
    outcomes = ("no_second","withdrawn") if r["basis"]=="none" else ("carried","failed","")
    if r["reported"] not in outcomes:
        raise ValueError("incompatible reported outcome and evidence basis")
    if r["basis"]=="named":
        if _number(r["listed"]) < 1:
            raise ValueError("listed must include at least one explicit response")
    elif r["listed"]:
        raise ValueError("only named evidence allows a listed count")
    if r["basis"]=="counts":
        _number(r["yes"])
        _number(r["no"])
    elif r["yes"] or r["no"]:
        raise ValueError("only count evidence allows supplied totals")


def parse(motion_bytes, ballot_bytes):
    records, ballots, locators = {}, defaultdict(dict), set()
    for row in _read(motion_bytes, MOTIONS, "motions.csv"):
        _validate(row)
        key = row["motion_id"]
        locator = row["body"], row["date"], row["source_url"].split("#")[0], row["locator"]
        if key in records or locator in locators:
            raise ValueError("duplicate motion or source position")
        records[key] = row
        locators.add(locator)
    if not records:
        raise ValueError("empty motion log")
    for row in _read(ballot_bytes, BALLOTS, "ballots.csv"):
        key, member, state = (row[x] for x in BALLOTS)
        _identifier(member)
        if key not in records or records[key]["basis"] != "named":
            raise ValueError("orphan response or unexpected individual evidence")
        if member in ballots[key]:
            raise ValueError("duplicate motion/member")
        if state not in ("Y", "N", "A", "U"):
            raise ValueError("state must be Y, N, A or U")
        ballots[key][member] = state
    for key, r in records.items():
        if r["basis"]=="named" and len(ballots[key])!=int(r["listed"]):
            raise ValueError(f"{key}: individual row count differs from listed responses")
    return records, ballots


def _result(row, responses):
    """Determine the tally before comparing it with the minute's statement."""
    basis = row["basis"]
    yes = no = abstain = unable = None
    observed = ""
    if basis=="named":
        counts = Counter(responses.values())
        yes,no,abstain,unable = (counts[k] for k in ("Y","N","A","U"))
        cast = {member:{"candidate": "carried" if state=="Y" else "failed"}
                for member,state in responses.items() if state in ("Y","N")}
        observed = tally(cast)["candidate"] or ""
    elif basis=="counts":
        yes, no = int(row["yes"]), int(row["no"])
        observed = "carried" if yes>no else "failed" if no>yes else ""
    if basis in ("none","unquantified"):
        check = "no_vote" if basis=="none" else "no_counts"
    elif yes+no == 0:
        check = "no_valid_votes"
    elif not observed:
        check = "tie"
    elif not row["reported"]:
        check = "missing_result"
    else:
        check = "match" if row["reported"] == observed else "mismatch"
    # An interpretation of a reported motion, never evidence of disbursement.
    if row["reported"] == "carried":
        meaning = {"approve":"approval", "deny":"denial", "conditional":"conditional",
                   "notice":"notification"}.get(row["kind"],"other_action")
    else:
        meaning = "no_inference"
    return {**row,"yes":yes,"no":no,"abstain":abstain,"unable":unable,
            "reconstructed":observed,"check":check,"reported_effect":meaning,
            "split":None if yes is None else int(yes>0 and no>0)}


def reconcile(records, ballots):
    """Link exact keys within one body. Never collapse separate motions."""
    rows = [_result(r,ballots.get(k,{})) for k,r in records.items()]
    series = defaultdict(list)
    for row in rows:
        if row["record_key"]:
            series[row["body"],row["record_key"]].append(row)
    for row in rows:
        group = series.get((row["body"],row["record_key"]),())
        flags = []
        if len(group)>1:
            if len({r["area"] for r in group if r["area"]})>1:
                flags.append("area_differs")
            if any(n>1 for n in Counter(r["kind"] for r in group).values()):
                flags.append("repeated_kind")
        row["related"] = "|".join(sorted(r["motion_id"] for r in group
                                        if r["motion_id"]!=row["motion_id"]))
        row["review"] = "|".join(flags)
    return sorted(rows,key=lambda r:(r["date"],r["body"],r["motion_id"]))


def summarise(rows):
    n = Counter(r["check"] for r in rows)
    count = {key:n[key] for key in METRICS}
    assessed = n["match"]+n["mismatch"]
    group = lambda r:(r["body"],r["record_key"])
    return dict(motions=len(rows),counts=count,
                reported_carried=sum(r["reported"]=="carried" for r in rows),
                evidence={k:sum(r["basis"]==k for r in rows) for k in BASIS},
                votes={k:sum(r[k] or 0 for r in rows) for k in ("yes","no","abstain","unable")},
                split=sum(r["split"] or 0 for r in rows),
                comparable=assessed,coverage=assessed/len(rows),
                agreement=n["match"]/assessed if assessed else None,
                constant_carried_matches=sum(r["reported"]=="carried" and
                    r["check"] in ("match","mismatch") for r in rows),
                repeated_keys=len({group(r) for r in rows if r["related"]}),
                flagged_keys=len({group(r) for r in rows if r["review"]}))


DIFF_FIELDS = ("motion_id", "member", "field", "primary", "second")


def compare_codings(primary, second):
    """Report literal differences. Neither transcription is a gold standard."""
    a, av = primary
    b, bv = second
    differences = []

    def add(member, field, x, y):
        differences.append(dict(zip(DIFF_FIELDS, (key, member, field, x, y), strict=True)))

    for key in sorted(a.keys() | b.keys()):
        if key not in a or key not in b:
            # Describe a missing motion once rather than counting its missing rows.
            add("", "motion", "present" if key in a else "", "present" if key in b else "")
            continue
        for field in MOTIONS[1:]:
            if a[key][field] != b[key][field]:
                add("", field, a[key][field], b[key][field])
        left, right = av.get(key, {}), bv.get(key, {})
        for member in sorted(left.keys() | right.keys()):
            if left.get(member) != right.get(member):
                add(member, "state", left.get(member, ""), right.get(member, ""))
    return differences


def _load(source):
    raw = {name: (source / name).read_bytes() for name in ("motions.csv", "ballots.csv")}
    parsed = parse(raw["motions.csv"], raw["ballots.csv"])
    return raw, parsed, {name: sha256(data).hexdigest() for name, data in raw.items()}


def audit(folder, target, compare=None):
    """Publish all outputs together. Never modify a submitted CSV or database."""
    from .research import write_csv
    source = BUNDLED if folder is None else Path(folder)
    target = Path(target)
    if target.exists():
        raise ValueError("choose a new audit directory")
    raw, primary, hashes = _load(source)
    rows = reconcile(*primary)
    report = {"code_version":__version__,"schema":"motion-v1",
              "bundled":all(data==(BUNDLED/name).read_bytes() for name,data in raw.items()),
              "sha256":hashes,
              **summarise(rows),
              "by_body":{b:summarise([r for r in rows if r["body"]==b])
                         for b in sorted({r["body"] for r in rows})}}
    if compare is not None:
        _, second, second_hashes = _load(Path(compare))
        differences = compare_codings(primary, second)
        report["comparison"] = {
            "sha256": second_hashes,
            "differences": len(differences),
            "motions_affected": sorted({r["motion_id"] for r in differences}),
            "identical_bytes": hashes == second_hashes,
        }
    template = (HERE/"static"/"minutes.html").read_text(encoding="utf8")
    data = json.dumps(dict(rows=rows,summary=report),separators=(",",":"),allow_nan=False)
    page = template.replace("/*AUDIT*/null",data.replace("<",r"\u003c"))
    target.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        out = Path(tmp)/"report"
        out.mkdir()
        write_csv(out/"decisions.csv",rows)
        if compare is not None:
            with (out / "differences.csv").open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=DIFF_FIELDS, lineterminator="\n")
                writer.writeheader()
                writer.writerows(differences)
        (out/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",
                                         encoding="utf-8",newline="\n")
        (out/"minutes.html").write_text(page,encoding="utf-8",newline="\n")
        out.rename(target)
    return report
