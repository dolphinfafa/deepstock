"""Identify registrants, original direct links and the visible Item 2.02 label using the 8-K primary only."""
from __future__ import annotations

from collections import Counter, defaultdict
from html.parser import HTMLParser
import re
from urllib.parse import unquote, urlsplit

from scripts.build_sec_event_history import document_url

FACTS = {"dei:entitycentralindexkey": "cik", "dei:documenttype": "form"}
VOID = set("area base br col embed hr img input link meta param source track wbr".split())
OMIT = {"head", "noscript", "style", "script", "template", "ix:header", "ix:hidden", "ix:resources", "ix:references"}
SUPPRESS = re.compile(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*(?:collapse|hidden)|"
                      r"font-size\s*:\s*0(?:px|pt)?)\s*(?:!important\s*)?(;|$)", re.I)
ITEM = re.compile(r"\bitem\s+2\s*\.\s*02(?!\d)", re.I)
SCHEMES = {"http://www.sec.gov/CIK", "https://www.sec.gov/CIK"}


def hidden(tag, attrs):
    return tag in OMIT or "hidden" in attrs or bool(SUPPRESS.search(attrs.get("style") or ""))


PERMANENT = re.compile(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*(?:collapse|hidden))"
                       r"\s*(?:!important\s*)?(;|$)", re.I)
SIZES = re.compile(r"(?:^|;)\s*font-size\s*:\s*([^;]*)", re.I)


def masking(tag, attrs, inherited, recover_size):
    """Separate inherited zero size from an explicitly suppressed subtree in the supplementary read."""
    blocked, zero = inherited
    if not recover_size:
        return blocked or hidden(tag, attrs), False
    style = attrs.get("style") or ""
    blocked = blocked or tag in OMIT or "hidden" in attrs or bool(PERMANENT.search(style))
    sizes = [v.strip().lower() for v in SIZES.findall(style)]
    if any(re.fullmatch(r"0(?:px|pt)?\s*(?:!important\s*)?", v) for v in sizes):
        zero = True
    elif len(sizes) == 1 and re.fullmatch(r"[1-9]\d{0,2}(?:\.\d+)?(?:pt|px)", sizes[0]):
        zero = False
    return blocked, zero


def compact(value):
    return " ".join(value.replace("\u200b", "").split())


def flags(attrs):
    return any(k in attrs for k in ("continuedat", "xsi:nil", "escape")) and (
        "continuedat" in attrs or any((attrs.get(k) or "").lower() not in ("", "false", "0")
                                     for k in ("xsi:nil", "escape")))


def destination(raw, event, filename):
    """Accept the literal relative filename or the corresponding SEC directory and filename."""
    if not raw or not isinstance(raw, str) or not raw.isascii() or any(ord(c) <= 32 or ord(c) == 127 for c in raw):
        return False
    try:
        part = urlsplit(raw)
    except ValueError:
        return False
    base = raw.split("#", 1)[0]
    if "?" in base or "\\" in base or base.startswith("//") or re.search(r"%(?:2f|5c|25|2e)", base, re.I):
        return False
    if part.scheme or part.netloc:
        if part.scheme != "https" or part.netloc.lower() != "www.sec.gov":
            return False
    path = unquote(part.path)
    if any(s == ".." for s in path.split("/")) or "%" in path:
        return False
    expected = urlsplit(document_url(event["cik"], event["accession"], filename)).path
    return path == expected or (not part.netloc and path in (filename, "./" + filename))


def tree(raw, *, recover_size=False):
    from lxml import etree
    parser = etree.HTMLParser(no_network=True, encoding="utf-8")
    root = etree.HTML(raw.encode("utf-8"), parser=parser)
    if root is None:
        return None
    facts, contexts, anchors, visible = [], [], [], []

    def visit(node, inherited):
        if not isinstance(node.tag, str):
            return
        state = masking(node.tag, node.attrib, inherited, recover_size)
        masked = any(state)
        if node.tag == "ix:nonnumeric":
            term = FACTS.get((node.get("name") or "").lower())
            if term:
                facts.append((term, node.get("contextref", ""), compact("".join(node.itertext())),
                              masked, flags(node.attrib) or any(True for _ in node.iterdescendants("ix:exclude"))))
        if node.tag == "xbrli:context":
            values = []
            for entity in node.iterchildren("xbrli:entity"):
                for identity in entity.iterchildren("xbrli:identifier"):
                    values.append((identity.get("scheme", ""), compact("".join(identity.itertext()))))
            contexts.append((node.get("id", ""), tuple(values)))
        if node.tag == "a" and node.get("href") is not None:
            anchors.append((node.get("href"), masked))
        if not masked and node.text:
            visible.append(node.text)
        for child in node:
            visit(child, state)
            if not masked and child.tail:
                visible.append(child.tail)

    visit(root, (False, False))
    return pack(facts, contexts, anchors, visible, bool(list(root.iter("base"))))


def pack(facts, contexts, anchors, visible, base):
    return dict(facts=sorted(facts), contexts=sorted(contexts), anchors=sorted(anchors),
                item=bool(ITEM.search(compact(" ".join(visible)))), base=base)


class Stream(HTMLParser):
    """Read the same four structures without building an HTML tree."""
    def __init__(self, *, recover_size=False):
        self.recover_size = recover_size
        super().__init__(convert_charrefs=True)
        self.frames = []
        self.contexts, self.facts, self.anchors, self.words = [], [], [], []
        self.invalid, self.base = False, False

    def handle_starttag(self, tag, attrs):
        values = {k: v or "" for k, v in attrs}
        if tag in ("a", "ix:nonnumeric", "xbrli:context", "xbrli:identifier") and len(values) != len(attrs):
            self.invalid = True
        parent = self.frames[-1] if self.frames else None
        state = masking(tag, values, parent["state"] if parent else (False, False), self.recover_size)
        masked = any(state)
        if tag == "base":
            self.base = True
        if tag == "a" and "href" in values:
            self.anchors.append((values["href"], masked))
        if tag in VOID:
            return
        node = dict(tag=tag, hidden=masked, state=state)
        if tag == "ix:nonnumeric" and values.get("name", "").lower() in FACTS:
            node.update(kind=FACTS[values["name"].lower()], ref=values.get("contextref", ""),
                        bad=flags(values), text=[])
        if tag == "ix:exclude":
            for enclosing in self.frames:
                if "kind" in enclosing:
                    enclosing["bad"] = True
        if tag == "xbrli:context":
            node.update(identifier=values.get("id", ""), codes=[])
        if (tag == "xbrli:identifier" and len(self.frames) >= 2 and parent["tag"] == "xbrli:entity"
                and self.frames[-2]["tag"] == "xbrli:context"):
            node.update(group=self.frames[-2]["codes"], scheme=values.get("scheme", ""), text=[])
        self.frames.append(node)

    def handle_data(self, data):
        if not self.frames or not self.frames[-1]["hidden"]:
            self.words.append(data)
        for node in self.frames:
            if "text" in node:
                node["text"].append(data)

    def handle_endtag(self, tag):
        for i in range(len(self.frames) - 1, -1, -1):
            if self.frames[i]["tag"] != tag:
                continue
            if any(set(n) & {"codes", "text"} for n in self.frames[i + 1:]):
                self.invalid = True
            node = self.frames[i]
            del self.frames[i:]
            if "kind" in node:
                self.facts.append((node["kind"], node["ref"], compact("".join(node["text"])), node["hidden"], node["bad"]))
            if "group" in node:
                node["group"].append((node["scheme"], compact("".join(node["text"]))))
            if "codes" in node:
                self.contexts.append((node["identifier"], tuple(node["codes"])))
            return

    def result(self):
        self.close()
        if self.invalid or any(set(n) & {"codes", "text"} for n in self.frames):
            return None
        return pack(self.facts, self.contexts, self.anchors, self.words, self.base)


def cik_number(value):
    return int(value) if re.fullmatch("[0-9]{1,10}", value) and int(value) > 0 else None


def identity(reading, cik):
    if reading is None:
        return dict(status="unreadable", scope="unreadable", hidden={}, contexts=0)
    terms, contexts = defaultdict(list), defaultdict(list)
    counts = Counter()
    for name, values in reading["contexts"]:
        value = None
        if len(values) == 1 and values[0][0] in SCHEMES:
            value = cik_number(values[0][1])
        contexts[name].append(value)
    invalid = False
    for kind, ref, text, masked, bad in reading["facts"]:
        if masked:
            counts[kind] += 1
        invalid |= bool(bad)
        terms[kind].append((ref, cik_number(text) if kind == "cik" else text.upper()))
    keys = {value for _, value in terms["cik"]}
    forms = {value for _, value in terms["form"]}
    identifiers = {v for names in contexts.values() for v in names}
    if not contexts:
        scope = "missing"
    elif "" in contexts or None in identifiers or any(len(v) != 1 for v in contexts.values()):
        scope = "indeterminate"
    elif cik not in identifiers:
        scope = "other"
    else:
        scope = "same" if len(identifiers) == 1 else "several"
    if invalid or None in keys:
        state = "malformed"
    elif not keys or not forms:
        state = "missing_facts"
    elif cik not in keys:
        state = "issuer_mismatch"
    elif forms != {"8-K"}:
        state = "form_mismatch"
    elif len(keys) > 1:
        state = "multiple_registrants"
    elif any(not ref or contexts.get(ref) != [cik] for group in terms.values() for ref, _ in group):
        state = "unresolved_context"
    else:
        state = "single"
    return dict(status=state, scope=scope, hidden=dict(counts), contexts=len(reading["contexts"]))


def check(raw, event, attachments, *, recover_size=False):
    native = tree(raw, recover_size=recover_size)
    alternate = Stream(recover_size=recover_size)
    alternate.feed(raw)
    other = alternate.result()
    identities = [identity(r, event["cik"]) for r in (native, other)]
    agree = (native is not None and other is not None and
             all(native[k] == other[k] for k in ("facts", "contexts")) and identities[0] == identities[1])
    status = identities[0]["status"] if agree else "readers_differ"
    single = agree and status == "single" and identities[0]["scope"] == "same"
    labels = [r["item"] if r else None for r in (native, other)]
    links = {}
    for name, version in attachments.items():
        sources = []
        for read in (native, other):
            if not read or read["base"]:
                sources.append([])
                continue
            sources.append(sorted([ref, masked] for ref, masked in read["anchors"] if destination(ref, event, name)))
        linked = bool(sources[0]) and sources[0] == sources[1]
        links[version] = dict(direct=linked, visible=linked and any(not hidden for _, hidden in sources[0]),
                              counts=[len(x) for x in sources])
    return dict(identity=identities, status=status, agree=agree, single=single, item=labels, links=links)
