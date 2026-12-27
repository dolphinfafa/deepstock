"""Link independent dated evidence to its original C1 case. Never assemble a record from different variants."""
from __future__ import annotations

from collections import Counter
from itertools import combinations

from scripts import report_cn_unit_months as precise
from scripts.capture_cn_comparative_supplement import EXTRA
from scripts.cn_comparative_fields import USABLE
from scripts.cn_comparative_issuer import AREA as NAMES
from scripts.cn_comparative_validation import POSITIVE, ROLES, coverage, supported
from scripts.cn_comparative_variant import (
    AREA, CONTROL, CURRENT, FIELDS, JOINED, LOCKS, ROOT, agreement, load, original, pin, require, simulate,
)
from scripts.cn_supplement_comparison import (
    conditional, difference, simulate as first_replay, title_positions, variations,
)
from scripts.report_cn_income_months import CONTROL as INCOME, REGISTRY, insert
from scripts.report_cn_issuer_months import RESULTS, variation
from scripts.report_cn_supplement_join import summarize
from scripts.report_cn_supplement_sources import ALL, FOUR


FROZEN = {
    "september": ("f0167a2ecbd3debfcb6e4a9dd30306e37d1b87ef8b14672b360cff32fadb9a3d",
                  "90d32712b410b491ff31ef9db80f7c38365be89fa02926b433c5bbeeb14422e2"),
    "title-supplement": ("a5cd42d2b5e9121c4897a8dc9ca5bbe6d270f8bade264e474618cc573e69b944",
                         "4b9dad335da3d7ff1130e3b75c1fbd5825a57ee0e6dfb70f10abdfb73fbf2a09"),
    "income_positions": ("9852952330ce019e42e7b3bb14bd26d4000c240fb2fb1cc2f406ca8679d25a7b",
                         "22e94e2b8aa2c0341378432e384812f9fe5533ea809ea1f2ba7b6166b5018eb7"),
    "extended_issuer": ("950e6d1fa83de59c9250b05b41071b372f5354879f0cfe2a71222749fcb20d9c",
                        "97b86ef0318274a0387ab6fb1f04072aa5cc9aa037412ee4885bb056703363b1"),
    "paired_issuer": ("66a4c4abfc6f501e4fa8fe1d6bce001e1aa1142f2e5beedd8b8aba730b3c1fe2",
                      "6b073ec200595ca5aec0146e56b258812ffbb9c64e4e71ac1f84306c4a2aa929"),
    "unit_positions": ("1bb990374c3a4b9dff69c9681cced0706d4a65ebd3b0b2ce0d6fa1d7106d1b3d",
                       "c7774ae435e52a191b5d5d5c4bce5f689f6e1eecdda75e29fd5c0bdcf8fea761"),
}
INITIAL = (EXTRA, "september")
IDENTITY = ("extended_issuer", "paired_issuer")
INDEX = "separate-evidence"
STATES = ("original", "individual", "open")


def original_controls(base, dataset):
    joined = load(base / ROOT / "joined-fields", JOINED)
    reference = load(base / AREA / "comparative-control", CONTROL)
    tags = agreement(dataset[0], reference["records"])
    require(joined["cohort"] == CURRENT and joined["source"] == CONTROL and joined["controls"] == tags
            and len(dataset[0]) == 17432 and len({(r["symbol"], r["cutoff"]) for r in dataset[0]}) == 17432,
            "Changed case key, original positions or arithmetic tags")
    return tags


def initial(base, dataset, packet):
    scope = packet["scope"]
    fields = load(base / ROOT / "fields", FIELDS)
    records, cases, papers, before, shared = dataset
    require(fields["records"] == papers and scope in INITIAL, "Different first controls")
    key = packet["supplement"]
    extra = load(base / ROOT / (FOUR if scope == EXTRA else ALL), key)
    if scope == EXTRA:
        require(extra["prior"] == fields["sources"]["additional"][1] and not before.keys() & extra["records"].keys(),
                "Unrelated historical spelling")
        locations, dates = title_positions(base, extra), conditional(base)
        before = before | extra["adjustments"]
    else:
        locations, dates = {}, {}
    revised, targets, matches = variations(fields, shared, extra, locations, scope)
    trial, checks = first_replay(records, cases, dates, revised, before, matches, targets)
    require(pin(matches) == packet["matches"], "Annual repeat control changed")
    return trial, checks, targets


def alternate(base, dataset, packet):
    scope, source = packet["scope"], packet["source"]
    unchanged, prior = dataset[2], dataset[4]
    if scope in IDENTITY:
        names = load(base / NAMES / RESULTS, source)
        revised, targets = variation(unchanged, names, paired=scope == "paired_issuer")
        positions = prior
    elif scope == "income_positions":
        require(source == INCOME, "Different original income tables")
        records = load(base / ROOT / REGISTRY, source)["records"]
        revised, positions = dict(unchanged), dict(prior)
        targets = {k for k, r in records.items() if r["pair"]}
        for k in sorted(targets):
            revised[k], positions[k] = insert(unchanged[k], prior[k], records[k])
    else:
        require(scope == "unit_positions" and source == precise.REVIEW, "Unknown variant")
        controls = load(base / ROOT / precise.AUDIT, source)
        revised, positions, targets = precise.apply(dataset, controls["records"])
    trial, changes, matches = simulate(dataset, revised, positions, targets, issuer=scope in IDENTITY)
    require(matches == packet["matches"], "Additional annual match differs")
    return trial, changes, targets


def compare_again(records, trial, tags, stats):
    for label in ("all", "opposite"):
        flags = [i for i, t in enumerate(tags) if label == "all" or t["result"] == label]
        actual = difference([records[i] for i in flags], [trial[i] for i in flags])
        require(actual == stats[label] and not actual["changes"].get("lost"), "Unregistered change of coverage")


def replay(base, dataset, tags, scope):
    dated, digest = FROZEN[scope]
    packet = load(base / ROOT / "supplement-dated", dated)
    summary = load(base / ROOT / "supplement-joined", digest)
    legacy = scope in INITIAL
    require(packet["scope"] == summary["scope"] == scope and packet["original"] == CURRENT
            and summary["original"] == JOINED and not packet["arithmetic_joined"]
            and not summary["combined_supplements"] and summary["dated" if legacy else "dates"] == dated
            and summary["sign_control" if legacy else "control"] == CONTROL
            and all(obj[k] == val for obj in (packet, summary) for k, val in LOCKS.items()),
            "Unknown comparison or changed reference")
    records = dataset[0]
    trial, checks, targets = (initial if legacy else alternate)(base, dataset, packet)
    require(len(trial) == len(records) == len(tags) and checks == packet["records"] and pin(trial) == packet["trial"]
            and sorted(targets) == packet["targets"] and len(targets) == summary["targets"]
            and summarize(checks) == summary["affected"], "Unreproducible replay")
    stats = {"all": summary["all_months"], "opposite": summary["opposite"]} if legacy else summary["comparisons"]
    compare_again(records, trial, tags, stats)
    changes = {(d["symbol"], d["cutoff"]): d for d in checks}
    require(len(changes) == len(checks), "Duplicate change record")
    gains, evidence = {}, {}
    for row, new in zip(records, trial, strict=True):
        key = row["symbol"], row["cutoff"]
        if key not in changes:
            require(row == new, "Untracked observation changed")
            continue
        observation = changes[key]
        require(observation["earlier"] == pin(row) and observation["later"] == pin(new)
                and observation["original"] == row["joint"][-1] and observation["status"] == new["joint"][-1]
                and row["pair"] == observation["pair"] == new["pair"], "Unrelated dated role")
        evidence[key] = dict(status=new["joint"][-1], group=new["group"], proof=observation["later"],
                             affected=observation["affected"], repeated=new["repeated"])
        if not coverage(row, "signed")["exact"] and coverage(new, "signed")["exact"]:
            affected = observation["affected"]
            require(affected and all(r["path"] in targets and r["result"] == "same" for r in affected.values())
                    and all(new["roles"][k]["exact"]["status"][-1] == "same" for k in ROLES)
                    and new["order"] == "same", "Missing a required role")
            gains[key] = dict(status=new["joint"][-1], group=new["group"], proof=observation["later"],
                              roles={k: v["path"] for k, v in sorted(affected.items())})
    require(len(gains) == stats["all"]["changes"]["gained"], "Missing gains")
    return gains, targets, evidence


def document(paper):
    """Only the private source descriptors. Do not return amounts or supplier field digests."""
    return {k: paper[k] for k in ("code", "stamp", "period", "source", "label", "publisher", "warnings",
                                 "complete", "scope_blocked", "signed_blocked", "native_warnings")}


def position(role, entry, papers):
    exact = entry["exact"]
    paths = exact["paths"]
    status = exact["status"][-1]
    require(len(paths) == len(set(paths)) and paths == [p for p in entry["paths"]
            if papers[p]["stamp"] == entry["stamp"]] and all(papers[p]["period"] == entry["period"] for p in paths),
            "Incomplete references to publication day")
    if len(paths) != 1:
        require(status == ("tie" if paths else "missing") and exact["before"] == "unavailable",
                "Expected a unique dated source")
    before = exact["before"]
    problems = [] if status == "same" else [status]
    if role == "comparison" and before in ("unconfirmed", "different"):
        problems.append("before_" + before)
    return dict(period=entry["period"], stamp=entry["stamp"], state=entry["state"], visible=entry["paths"],
                exact=paths, status=status, before=before, tests=exact["status"], amount_status=exact.get("raw"),
                problems=problems)


def catalogue(row, tag, papers, alternatives):
    key = row["symbol"], row["cutoff"]
    roles = {k: position(k, row["roles"][k], papers) for k in ROLES}
    original_state = supported(row["roles"], -1, row["order"])
    bad = [k for k in ROLES if roles[k]["problems"]]
    require(row["joint"][-1] == original_state
            and (original_state in POSITIVE) == (not bad and row["order"] == "same"),
            "Unexplained initial approval or veto")
    revised = {k: v[key] for k, v in alternatives.items() if key in v}
    gained = {k: r["status"] for k, r in revised.items() if r["status"] in POSITIVE and original_state not in POSITIVE}
    for scope, new in revised.items():
        require(scope in FROZEN and (original_state not in POSITIVE or new["status"] in POSITIVE),
                "Unknown comparison or lost support")
        if scope in gained:
            require(row["order"] == "same" and set(bad) <= new["affected"].keys()
                    and all(v["result"] == "same" for v in new["affected"].values())
                    and all(papers[v["path"]]["stamp"] == roles[k]["stamp"]
                            and papers[v["path"]]["period"] == roles[k]["period"]
                            and (scope == EXTRA or roles[k]["exact"] == [v["path"]])
                            for k, v in new["affected"].items()), "An individual demonstration is incomplete")
    state = "original" if original_state in POSITIVE else ("individual" if gained else "open")
    require("paired_issuer" not in gained or "extended_issuer" in gained, "A restricted variant enlarged the cohort")
    has_before = original_state == "with_before" or "with_before" in gained.values()
    sole = ((state == "original" and row["group"] == "all_sole")
            or any(revised[k]["group"] == "all_sole" for k in gained))
    sole_before = ((state == "original" and sole and has_before)
                   or any(revised[k]["group"] == "all_sole" and v == "with_before" for k, v in gained.items()))
    return dict(symbol=key[0], cutoff=key[1], history=pin(row), pair=row["pair"], result=tag["result"],
                control=tag["source"], group=row["group"], order=row["order"], transition=row["reorganization"],
                original=original_state, state=state, with_before=has_before, sole=sole, sole_before=sole_before,
                variants=revised, gained=gained, roles=roles, blocked=bad)


def keys(rows):
    return {(r["symbol"], r["cutoff"]) for r in rows}


def overlap(groups):
    return {a + "/" + b: len(groups[a] & groups[b]) for a, b in combinations(FROZEN, 2) if groups[a] & groups[b]}


def dimensions(rows):
    return dict(months=len(rows), pairs=len({r["pair"] for r in rows}), issuers=len({r["symbol"] for r in rows}),
                with_before=sum(r["with_before"] for r in rows), sole=sum(r["sole"] for r in rows),
                sole_before=sum(r["sole_before"] for r in rows))


def status(rows):
    groups = {state: [r for r in rows if r["state"] == state] for state in STATES}
    variants = {k: keys([r for r in rows if k in r["gained"]]) for k in FROZEN}
    require(len(keys(rows)) == len(rows) == sum(map(len, groups.values()))
            and set().union(*variants.values()) == keys(groups["individual"])
            and variants["paired_issuer"] <= variants["extended_issuer"], "Repeated case, omitted case or gain")
    return dict(**dimensions(rows), states={k: dimensions(v) for k, v in groups.items()},
                demonstrated=dimensions(groups["original"] + groups["individual"]),
                originals=Counter(r["original"] for r in rows),
                variants={k: len(v) for k, v in variants.items()}, overlapping_months=overlap(variants),
                combinations=Counter("+".join(sorted(r["gained"])) for r in groups["individual"]),
                multiple_types_of_support=sum(len(set(r["gained"].values())) > 1 for r in groups["individual"]))


def classify(row):
    """Differences between one role, one physical document, an unavailable day and a split publication."""
    if row["order"] != "same":
        return "split_day"
    positions = [row["roles"][k] for k in row["blocked"]]
    require(positions, "An unsupported month has no cause")
    if any(not p["exact"] for p in positions):
        return "missing_day"
    if any(len(p["exact"]) > 1 for p in positions):
        return "multiple_candidates"
    if len(positions) == 1:
        return "one_role"
    single = len({p["exact"][0] for p in positions}) == 1
    require(not single or set(row["blocked"]) == {"current", "comparison"}, "Unexpected repeated physical role")
    return "one_document" if single else "several_documents"


def single_cause(row, papers):
    """Separate competing vetoes even when the first failed check hides all later checks."""
    if classify(row) not in ("one_role", "one_document"):
        return None
    obstacles = set()
    for k in row["blocked"]:
        pos = row["roles"][k]
        p, = pos["exact"]
        doc = papers[p]
        if not doc["complete"]:
            obstacles.add("incomplete")
        if doc["label"] != "unmarked":
            obstacles.add(doc["label"])
        if doc["publisher"] not in USABLE:
            obstacles.add("identity")
        obstacles.update(doc["warnings"])
        if doc["scope_blocked"]:
            obstacles.add("scope")
        elif doc["signed_blocked"]:
            obstacles.add("signed_position")
        if pos["amount_status"][-1] == "different":
            obstacles.add("different")
        obstacles.update(pos["problems"])
    require(obstacles, "Missing detailed veto")
    return "+".join(sorted(obstacles))


def work(rows, papers):
    """Count shared originals once per reason, preserving one-role and two-column classes."""
    groups = {}
    causes = Counter()
    for r in rows:
        case = single_cause(r, papers)
        if not case:
            continue
        causes[case] += 1
        groups.setdefault(case if "+" not in case else "multiple", []).append(r)
    out = {}
    for k, members in groups.items():
        paths = {r["roles"][b]["exact"][0] for r in members for b in r["blocked"]}
        out[k] = dict(months=len(members), pairs=len({r["pair"] for r in members}),
                      issuers=len({r["symbol"] for r in members}), files=len(paths),
                      single_role=sum(len(r["blocked"]) == 1 for r in members),
                      publishers=Counter(papers[p]["publisher"] for p in paths),
                      periods=Counter(papers[p]["period"][4:] for p in paths))
    return dict(reasons=causes, groups=out)


def diagnostics(rows, papers):
    """Count only the initial obstacles. A union of positive demonstrations never repairs other observations."""
    blocked = [r for r in rows if r["state"] == "open"]
    cases = [(r, classify(r)) for r in blocked]
    paths = {p for r in blocked for k in r["blocked"] for p in r["roles"][k]["exact"]}
    missing = {(r["symbol"], p["period"], p["stamp"]) for r in blocked
               for k in r["blocked"] if not (p := r["roles"][k])["exact"]}
    issue = Counter()
    primary = Counter()
    count = Counter()
    role = {}
    for k in ROLES:
        position_rows = [r["roles"][k] for r in blocked if k in r["blocked"]]
        docs = {v for p in position_rows for v in p["exact"]}
        role[k] = dict(uses=len(position_rows), files=len(docs), primary=Counter(p["status"] for p in position_rows),
                       before=Counter(p["before"] for p in position_rows) if k == "comparison" else {},
                       raw=Counter(p["amount_status"][-1] for p in position_rows if p["amount_status"]))
    for r, kind in cases:
        count[kind] += 1
        entries = [r["roles"][k] for k in r["blocked"]]
        issues = {v for p in entries for v in p["problems"]}
        issue.update(issues)
        if kind in ("one_role", "one_document"):
            primary[(kind + "/" + "+".join(sorted(issues)))] += 1
    require(sum(count.values()) == len(blocked) and sum(v["uses"] for v in role.values())
            == sum(len(r["blocked"]) for r in blocked), "Residual history count changed")
    return dict(**dimensions(blocked), classes=count, reasons_by_month=issue, one_source=primary,
                one_file_detail=work(blocked, papers), roles=role,
                affected_files=len(paths), absent_days=len(missing),
                tied_days=len({(r["symbol"], p["period"], p["stamp"]) for r in blocked
                              for k in r["blocked"] if len((p := r["roles"][k])["exact"]) > 1}),
                publishers=Counter(papers[p]["publisher"] for p in paths),
                labels=Counter(papers[p]["label"] for p in paths), incomplete=sum(not papers[p]["complete"] for p in paths),
                scope=sum(bool(papers[p]["scope_blocked"]) for p in paths),
                signed=sum(bool(papers[p]["signed_blocked"]) for p in paths),
                warnings=Counter(w for p in paths for w in set(papers[p]["warnings"])),
                patterns=Counter("+".join(r["blocked"]) or "clock" for r in blocked))


def slices(rows, papers):
    different = [r for r in rows if r["result"] == "opposite"]
    populations = dict(all=rows, opposite=different,
                       date_gaps=[r for r in rows if r["group"] in {"no_exact", "absent"}],
                       split_day=[r for r in rows if r["order"] != "same"],
                       transition=[r for r in rows if r["transition"]],
                       versions=[r for r in rows if r["group"] == "versions"],
                       all_sole=[r for r in rows if r["group"] == "all_sole"])
    require(list(map(len, populations.values())) == [17432, 309, 402, 72, 11, 2999, 14031],
            "Changed original timeline")
    groups = {k: status(v) for k, v in populations.items()}
    require(not any(groups[k]["states"]["original"]["months"] for k in ("date_gaps", "split_day", "transition"))
            and groups["split_day"]["states"]["open"]["months"] == 72
            and all(set(r["gained"]) <= {EXTRA} for r in populations["date_gaps"]),
            "Unrelated rescue or original exception")
    return groups, {k: diagnostics(populations[k], papers) for k in ("all", "opposite")}


def inventory(base):
    dataset = original(base)
    tags = original_controls(base, dataset)
    sources = dict(dataset[2])
    titles = load(base / ROOT / "supplement-dated", FROZEN[EXTRA][0])
    extra = load(base / ROOT / FOUR, titles["supplement"])["records"]
    require(len(extra) == 4 and not sources.keys() & extra.keys(), "Original source overwritten")
    sources.update(extra)
    papers = {p: document(r) for p, r in sources.items()}
    variants, targets, gains = {}, {}, {}
    for k in FROZEN:
        positive, targets[k], variants[k] = replay(base, dataset, tags, k)
        gains[k] = set(positive)
    require(gains[IDENTITY[1]] <= gains[IDENTITY[0]] and targets[IDENTITY[1]] <= targets[IDENTITY[0]],
            "Restricted identity search gained an independent document")
    rows = [catalogue(r, t, papers, variants) for r, t in zip(dataset[0], tags, strict=True)]
    require(all(keys([r for r in rows if k in r["gained"]]) == cases for k, cases in gains.items()),
            "Additional month outside the original study")
    groups, residual = slices(rows, papers)
    return dict(records=rows, documents=papers, original=CURRENT, joined=JOINED, controls=CONTROL,
                comparisons={k: list(v) for k, v in FROZEN.items()}, groups=groups, residual=residual,
                files={k: len(v) for k, v in targets.items()}, overlapping_files=overlap(targets),
                combined_supplements=False, **LOCKS)
