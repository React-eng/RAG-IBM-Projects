"""
Accessibility preview for tagged PDFs.

A tagged PDF carries a structure tree (/StructTreeRoot) that works like a DOM:
H1, P, Table > TR > TH/TD, Figure with /Alt, and so on. Screen readers and
"export to HTML" both read this tree, not what the page looks like.

This module:
  1. walks that tree (like React walking its virtual DOM),
  2. attaches the real text of each tag by following its marked-content IDs (MCIDs),
  3. runs Acrobat-style checks (missing alt text, tables with no headers, skipped
     heading levels, untagged text...),
  4. diffs two versions of the tree so you can see exactly what a remediation changed.

It never modifies the PDF. Fixes are still made in Acrobat/Equidox via tags.
"""
from __future__ import annotations

import difflib
import io
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from pdfminer.pdfdevice import PDFTextDevice
from pdfminer.pdfdocument import PDFDocument, PDFPasswordIncorrect
from pdfminer.pdffont import PDFUnicodeNotDefined
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage
from pdfminer.pdfparser import PDFParser
from pdfminer.pdftypes import PDFObjRef, resolve1
from pdfminer.psparser import PSLiteral
from pdfminer.utils import decode_text

MAX_DEPTH = 200
STANDARD_ROLES = {
    "Document", "Part", "Art", "Sect", "Div", "BlockQuote", "Caption", "TOC", "TOCI", "Index",
    "NonStruct", "Private", "H", "H1", "H2", "H3", "H4", "H5", "H6", "P", "L", "LI", "Lbl", "LBody",
    "Table", "TR", "TH", "TD", "THead", "TBody", "TFoot", "Span", "Quote", "Note", "Reference",
    "BibEntry", "Code", "Link", "Annot", "Ruby", "Warichu", "Figure", "Formula", "Form",
    "DocumentFragment", "Aside", "Title", "FENote", "Sub", "Em", "Strong", "Artifact",
}


# ---------- 1. Text per marked-content ID ----------

class _TextRun:
    """Characters for one MCID, with spaces inserted from glyph positions (PDFs rarely store real spaces)."""

    def __init__(self) -> None:
        self.chars: list[str] = []
        self.last: tuple[float, float, float] | None = None  # (x_end, y, font_size) of the previous glyph

    def add(self, ch: str, x0: float, x1: float, y: float, size: float) -> None:
        if self.last and self.chars and not self.chars[-1].isspace() and not ch.isspace():
            px1, py, psize = self.last
            if abs(y - py) > 0.5 * max(size, psize) or x0 - px1 > 0.2 * size:
                self.chars.append(" ")  # new line or a visible gap between words
        self.chars.append(ch)
        self.last = (x1, y, size)

    def text(self) -> str:
        return " ".join("".join(self.chars).split())


class _MarkedContentCollector(PDFTextDevice):
    """A pdfminer 'device' that records which text sits inside which MCID (and which text is untagged)."""

    def __init__(self, rsrcmgr: PDFResourceManager) -> None:
        super().__init__(rsrcmgr)
        self.page_index = 0
        self.stack: list[tuple[str, int | None]] = []
        self.runs: dict[tuple[int, int], _TextRun] = defaultdict(_TextRun)
        self.untagged = _TextRun()
        self.untagged_chars = 0

    def begin_tag(self, tag: PSLiteral, props: Any = None) -> None:
        props = resolve1(props)
        mcid = props.get("MCID") if isinstance(props, dict) else None
        self.stack.append((tag.name if isinstance(tag, PSLiteral) else str(tag), mcid))

    def end_tag(self) -> None:
        if self.stack:
            self.stack.pop()

    def render_char(self, matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate) -> float:  # noqa: ANN001
        adv = font.char_width(cid) * fontsize * scaling
        try:
            ch = font.to_unichr(cid)
        except PDFUnicodeNotDefined:
            return adv
        if any(tag == "Artifact" for tag, _ in self.stack):
            return adv  # artifacts (headers, footers, decoration) are meant to be skipped
        a, _, _, d, x0, y = matrix
        size = fontsize * max(abs(a), abs(d)) or 1.0
        mcid = next((m for _, m in reversed(self.stack) if m is not None), None)
        if mcid is None:
            if not ch.isspace():
                self.untagged_chars += 1
            self.untagged.add(ch, x0, x0 + adv * a, y, size)
        else:
            self.runs[(self.page_index, mcid)].add(ch, x0, x0 + adv * a, y, size)
        return adv

    @property
    def text(self) -> dict[tuple[int, int], list[str]]:
        return {k: [r.text()] for k, r in self.runs.items()}

    @property
    def untagged_samples(self) -> list[str]:
        t = self.untagged.text()
        return [t[i:i + 60] for i in range(0, min(len(t), 180), 60)] if t else []


def _collect_text(doc: PDFDocument) -> tuple[_MarkedContentCollector, dict[int, int]]:
    rsrcmgr = PDFResourceManager()
    device = _MarkedContentCollector(rsrcmgr)
    interpreter = PDFPageInterpreter(rsrcmgr, device)
    page_index_by_objid: dict[int, int] = {}
    for i, page in enumerate(PDFPage.create_pages(doc)):
        page_index_by_objid[page.pageid] = i
        device.page_index = i
        device.stack = []
        interpreter.process_page(page)
    return device, page_index_by_objid


# ---------- 2. Structure tree ----------

@dataclass
class Node:
    id: str
    role: str            # tag as written in the PDF (may be custom, e.g. "Heading1")
    std_role: str        # after /RoleMap, e.g. "H1"
    page: int | None     # 1-based
    text: str = ""
    alt: str | None = None
    actual_text: str | None = None
    lang: str | None = None
    attrs: dict[str, Any] = field(default_factory=dict)
    children: list["Node"] = field(default_factory=list)
    # Text and child tags in reading order, e.g. ["Call the help line or visit", <Link>, "."]
    content: list["str | Node"] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "role": self.role, "stdRole": self.std_role, "page": self.page,
            "text": self.text, "alt": self.alt, "actualText": self.actual_text, "lang": self.lang,
            "attrs": self.attrs, "children": [c.to_dict() for c in self.children],
            "content": [{"text": c} if isinstance(c, str) else {"nodeId": c.id} for c in self.content],
        }


def _name(v: Any) -> str | None:
    v = resolve1(v)
    if isinstance(v, PSLiteral):
        return v.name
    if isinstance(v, bytes):
        return v.decode("latin-1")
    return v if isinstance(v, str) else None


def _str(v: Any) -> str | None:
    v = resolve1(v)
    if isinstance(v, bytes):
        return decode_text(v).strip()
    return v.strip() if isinstance(v, str) else None


def _std_role(role: str, rolemap: dict) -> str:
    seen = set()
    while role not in STANDARD_ROLES and role in rolemap and role not in seen:
        seen.add(role)
        role = _name(rolemap[role]) or role
    return role


def _table_attrs(elem: dict) -> dict[str, Any]:
    """Pull the attributes that matter for tables (Scope, ColSpan, RowSpan, Headers)."""
    out: dict[str, Any] = {}
    a = resolve1(elem.get("A"))
    for attr in a if isinstance(a, list) else [a]:
        attr = resolve1(attr)
        if not isinstance(attr, dict):
            continue
        for key in ("Scope", "ColSpan", "RowSpan"):
            if key in attr:
                out[key] = _name(attr[key]) or resolve1(attr[key])
    return out


class _TreeBuilder:
    def __init__(self, rolemap: dict, mc_text: dict, page_index: dict[int, int]) -> None:
        self.rolemap = rolemap
        self.mc_text = mc_text
        self.page_index = page_index
        self.visited: set[int] = set()
        self.counter = 0

    def _page_of(self, elem: dict, inherited: int | None) -> int | None:
        pg = elem.get("Pg")
        if isinstance(pg, PDFObjRef) and pg.objid in self.page_index:
            return self.page_index[pg.objid]
        return inherited

    def build(self, ref: Any, page: int | None, depth: int) -> Node | None:
        if isinstance(ref, PDFObjRef):
            if ref.objid in self.visited:
                return None  # guard against cycles in broken PDFs
            self.visited.add(ref.objid)
        elem = resolve1(ref)
        if not isinstance(elem, dict) or depth > MAX_DEPTH:
            return None
        role = _name(elem.get("S")) or "Unknown"
        page = self._page_of(elem, page)
        self.counter += 1
        node = Node(
            id=f"n{self.counter}", role=role, std_role=_std_role(role, self.rolemap),
            page=None if page is None else page + 1,
            alt=_str(elem.get("Alt")), actual_text=_str(elem.get("ActualText")),
            lang=_str(elem.get("Lang")), attrs=_table_attrs(elem),
        )
        def add_text(parts: list[str]) -> None:
            t = " ".join(" ".join(parts).split())
            if not t:
                return
            if node.content and isinstance(node.content[-1], str):
                node.content[-1] += " " + t  # merge neighbouring MCIDs into one run
            else:
                node.content.append(t)

        kids = resolve1(elem.get("K"))
        for kid in kids if isinstance(kids, list) else [kids]:
            resolved = resolve1(kid)
            if isinstance(resolved, int) and page is not None:          # plain MCID
                add_text(self.mc_text.get((page, resolved), []))
            elif isinstance(resolved, dict) and _name(resolved.get("Type")) == "MCR":  # MCID on another page
                kp = self._page_of(resolved, page)
                mcid = resolve1(resolved.get("MCID"))
                if kp is not None and isinstance(mcid, int):
                    add_text(self.mc_text.get((kp, mcid), []))
            elif isinstance(resolved, dict) and _name(resolved.get("Type")) == "OBJR":
                continue  # link/annotation object reference; the Link tag itself is the node
            elif isinstance(resolved, dict):
                child = self.build(kid, page, depth + 1)
                if child:
                    node.children.append(child)
                    node.content.append(child)
        node.text = " ".join(c for c in node.content if isinstance(c, str))
        return node


# ---------- 3. Checks ----------

@dataclass
class Issue:
    severity: str  # "error" | "warning" | "info"
    rule: str
    message: str
    node_id: str | None = None

    def to_dict(self) -> dict:
        return {"severity": self.severity, "rule": self.rule, "message": self.message, "nodeId": self.node_id}


def _all_text(n: Node) -> str:
    return " ".join([n.actual_text or n.text] + [_all_text(c) for c in n.children]).strip()


GENERIC_ROLES = {"NonStruct", "Div", "Span", "Sect", "Part", "P"}


def _looks_like_table(n: Node) -> bool:
    """A grid of generic tags: 2+ rows, each with 2+ text-only cells, and no real structure inside."""
    rows = n.children
    if len(rows) < 2 or any(r.std_role not in GENERIC_ROLES for r in rows):
        return False
    for row in rows:
        cells = row.children
        if len(cells) < 2 or any(c.std_role not in GENERIC_ROLES or any(g.std_role not in GENERIC_ROLES for g in c.children) for c in cells):
            return False
    return True


def _walk(n: Node, parent: Node | None = None):
    yield n, parent
    for c in n.children:
        yield from _walk(c, n)


def _check(root: Node | None, meta: dict, untagged_chars: int, untagged_samples: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    if root is None:
        return [Issue("error", "Tagged PDF", "This PDF has no tags. Screen readers and HTML export have nothing to read.")]
    if not meta.get("marked"):
        issues.append(Issue("warning", "Tagged PDF", "MarkInfo /Marked is not set to true."))
    if not meta.get("lang"):
        issues.append(Issue("warning", "Primary language", "No document language is set (catalog /Lang)."))
    if not meta.get("title"):
        issues.append(Issue("warning", "Title", "No document title in the PDF properties."))
    elif not meta.get("display_doc_title"):
        issues.append(Issue("info", "Title", "Title exists but 'Show document title' (DisplayDocTitle) is off."))
    if untagged_chars:
        sample = "; ".join(f'"{s}"' for s in untagged_samples[:3])
        issues.append(Issue("error", "Tagged content", f"{untagged_chars} characters of text are not in any tag (e.g. {sample})."))

    last_heading = 0
    h1_count = 0
    for node, parent in _walk(root):
        r, pr = node.std_role, parent.std_role if parent else None
        label = f"{r} on page {node.page}" if node.page else r

        if r == "Figure" and not (node.alt or node.actual_text):
            issues.append(Issue("error", "Figures alternate text", f"{label} has no alt text. Needs a human description.", node.id))
        if r == "Formula" and not (node.alt or node.actual_text):
            issues.append(Issue("error", "Other elements alternate text", f"{label} has no alt text.", node.id))
        if r == "Link" and not _all_text(node) and not node.alt:
            issues.append(Issue("error", "Link text", f"{label} has no readable text.", node.id))

        if r in {"H1", "H2", "H3", "H4", "H5", "H6"}:
            level = int(r[1])
            h1_count += level == 1
            if last_heading and level > last_heading + 1:
                issues.append(Issue("warning", "Heading nesting", f"Heading jumps from H{last_heading} to H{level} (\"{_all_text(node)[:60]}\").", node.id))
            last_heading = level
            if not _all_text(node):
                issues.append(Issue("warning", "Heading text", f"{label} is empty.", node.id))

        if r == "Table":
            rows = [n for n, _ in _walk(node) if n.std_role == "TR"]
            if not any(n.std_role == "TH" for n, _ in _walk(node)):
                issues.append(Issue("error", "Table headers", f"{label} has no TH header cells. HTML export will produce a table with no headers.", node.id))
            if not rows:
                issues.append(Issue("error", "Table rows", f"{label} has no TR rows.", node.id))
            widths = {
                sum(int(c.attrs.get("ColSpan", 1) or 1) for c in row.children if c.std_role in {"TH", "TD"})
                for row in rows
            }
            if len(widths) > 1:
                issues.append(Issue("warning", "Table regularity", f"{label} rows have different cell counts {sorted(widths)}. Check for missing cells or spans.", node.id))
        if r in GENERIC_ROLES and _looks_like_table(node):
            rows = len(node.children)
            issues.append(Issue("warning", "Table tagging", f"{label} is laid out like a table ({rows} rows) but isn't tagged as Table/TR/TH/TD. HTML export will lose the table.", node.id))
        if r == "TR" and pr not in {"Table", "THead", "TBody", "TFoot"}:
            issues.append(Issue("error", "Table structure", f"TR is inside {pr}, not a Table.", node.id))
        if r in {"TH", "TD"} and pr != "TR":
            issues.append(Issue("error", "Table structure", f"{r} is inside {pr}, not a TR.", node.id))
        if r == "TH" and "Scope" not in node.attrs:
            issues.append(Issue("info", "Table headers", f"TH \"{_all_text(node)[:40]}\" has no Scope (Row/Column).", node.id))

        if r == "LI" and pr != "L":
            issues.append(Issue("error", "List items", f"LI is inside {pr}, not an L list.", node.id))
        if r == "L" and any(c.std_role != "LI" for c in node.children):
            issues.append(Issue("warning", "List items", f"{label} contains children that are not LI.", node.id))

        if node.id != "root" and node.role not in STANDARD_ROLES and node.std_role == node.role:
            issues.append(Issue("warning", "Role mapping", f"Custom tag <{node.role}> isn't mapped to a standard tag.", node.id))

    if h1_count == 0:
        issues.append(Issue("warning", "Headings", "No H1 heading found."))
    elif h1_count > 1:
        issues.append(Issue("info", "Headings", f"{h1_count} H1 headings found. Usually there is one."))
    return issues


# ---------- 4. Analyze + diff ----------

@dataclass
class A11yReport:
    id: str
    filename: str
    pages: int
    tagged: bool
    meta: dict
    root: Node | None
    issues: list[Issue]
    untagged_chars: int

    def to_dict(self) -> dict:
        counts = {s: sum(i.severity == s for i in self.issues) for s in ("error", "warning", "info")}
        return {
            "docId": self.id, "filename": self.filename, "pages": self.pages, "tagged": self.tagged,
            "meta": self.meta, "tree": self.root.to_dict() if self.root else None,
            "issues": [i.to_dict() for i in self.issues], "counts": counts,
            "untaggedChars": self.untagged_chars,
        }


def analyze_pdf(filename: str, data: bytes) -> A11yReport:
    try:
        doc = PDFDocument(PDFParser(io.BytesIO(data)))  # empty user password is tried automatically
    except PDFPasswordIncorrect as e:
        raise ValueError("This PDF is password-protected. Remove the password and upload it again.") from e

    catalog = doc.catalog
    info = resolve1(doc.info[0]) if doc.info else {}
    prefs = resolve1(catalog.get("ViewerPreferences")) or {}
    meta = {
        "title": _str(info.get("Title")) if isinstance(info, dict) else None,
        "lang": _str(catalog.get("Lang")),
        "marked": bool(resolve1((resolve1(catalog.get("MarkInfo")) or {}).get("Marked"))),
        "display_doc_title": bool(resolve1(prefs.get("DisplayDocTitle"))) if isinstance(prefs, dict) else False,
    }

    collector, page_index = _collect_text(doc)
    struct_root = resolve1(catalog.get("StructTreeRoot"))
    root: Node | None = None
    if isinstance(struct_root, dict):
        rolemap = {k: v for k, v in (resolve1(struct_root.get("RoleMap")) or {}).items()}
        builder = _TreeBuilder(rolemap, collector.text, page_index)
        root = Node(id="root", role="StructTreeRoot", std_role="StructTreeRoot", page=None)
        kids = resolve1(struct_root.get("K"))
        for kid in kids if isinstance(kids, list) else [kids]:
            child = builder.build(kid, None, 0)
            if child:
                root.children.append(child)
                root.content.append(child)

    issues = _check(root, meta, collector.untagged_chars, collector.untagged_samples)
    return A11yReport(str(uuid.uuid4()), filename, len(page_index), root is not None, meta, root, issues, collector.untagged_chars)


def _outline(root: Node | None) -> list[str]:
    """Flatten the tree into indented lines, like a serialized DOM, so versions can be diffed."""
    lines: list[str] = []

    def visit(n: Node, depth: int) -> None:
        if n.id != "root":
            bits = [n.std_role if n.std_role == n.role else f"{n.role}→{n.std_role}"]
            if n.alt:
                bits.append(f'alt="{n.alt}"')
            if n.attrs:
                bits.append(" ".join(f"{k}={v}" for k, v in n.attrs.items()))
            if n.text:
                bits.append(f'"{n.text[:80]}"')
            lines.append("  " * depth + " ".join(bits))
        for c in n.children:
            visit(c, depth + (n.id != "root"))

    if root:
        visit(root, 0)
    return lines


def diff_reports(before: A11yReport, after: A11yReport) -> dict:
    a, b = _outline(before.root), _outline(after.root)
    ops = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        ops.append({"op": tag, "before": a[i1:i2], "after": b[j1:j2]})

    def key(i: Issue) -> tuple:
        return (i.rule, i.message)

    before_keys, after_keys = {key(i) for i in before.issues}, {key(i) for i in after.issues}
    return {
        "before": {"filename": before.filename, "counts": before.to_dict()["counts"]},
        "after": {"filename": after.filename, "counts": after.to_dict()["counts"]},
        "ops": ops,
        "fixedIssues": [i.to_dict() for i in before.issues if key(i) not in after_keys],
        "newIssues": [i.to_dict() for i in after.issues if key(i) not in before_keys],
    }


class A11yStore:
    def __init__(self) -> None:
        self._reports: dict[str, A11yReport] = {}

    def add(self, filename: str, data: bytes) -> A11yReport:
        report = analyze_pdf(filename, data)
        self._reports[report.id] = report
        return report

    def get(self, report_id: str) -> A11yReport | None:
        return self._reports.get(report_id)
