"""Data pipeline: PDF -> clean printed pages -> chunks (owner: data pipeline).

S1 (IFAB Laws of the Game 2026/27) is distributed as a *double-page* PDF: each PDF page is a
spread holding two printed pages. Spread n holds printed pages 2n-2 (left half) and 2n-1 (right
half); this was checked against the running headers ("... | Law 9 | ... 101"). We therefore crop
every spread into two halves with pdfplumber so that citations use the printed page number.

Generated with Claude Code (see ATTRIBUTION.md).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import ssl
import urllib.request
from collections import Counter
from dataclasses import dataclass, asdict
from pathlib import Path

import pdfplumber
from pdfplumber.utils import extract_text as chars_to_text

ROOT = Path(__file__).resolve().parents[2]
CORPUS_DIR = ROOT / "data" / "corpus"
PROC_DIR = ROOT / "data" / "processed"

# The PDFs are in data/corpus/ (IFAB's copyright: private repository only). `ensure_sources` downloads any that are missing from IFAB's own sites.
# sha256 pins the exact edition, because gold labels and citations depend on its page numbers.
SOURCES = {
    "S1": {"file": "S1_laws_of_the_game_2026_27.pdf", "spread": True,
           "url": "https://downloads.theifab.com/downloads/laws-of-the-game-202627-double-pages?l=en",
           "sha256": "db0ed5d111e261dfff50ff59596ce352eabe9f71b60b6ba9c153bf6d8063abf3"},
    "S2": {"file": "S2_football_rules_simplified.pdf", "spread": False,
           "url": "https://www.footballrules.com/pdf/43623/1780500686-theifab_football-rules-202627.pdf",
           "sha256": "d5af8d36a1d8034407581205fcebca9016f2b6bd882702cc16633f216fe8d1bc"},
    "S3": {"file": "S3_circular_32_agm_2026.pdf", "spread": False,
           "url": "https://downloads.theifab.com/downloads/circular-32?l=en",
           "sha256": "debb841ec9dc9188e2c92ea3110ecba8c52240abbf940bd5f92d2f1bb68c69db"},
}

# Running header of an S1 right-hand page: 'Laws of the Game 2026/27 | Law 9 | The Ball in and out of Play 101'.
# The title part is optional (front matter has only a section name). The trailing number is the printed page.
HEADER_RE = re.compile(
    r"Laws of the Game 2026/27\s*\|\s*(?P<sec>[^|\n]+?)(?:\s*\|\s*(?P<title>[^\n]+?))?\s+(?P<page>\d{1,3})\s*$",
    re.M,
)
# The same header in PDF reading order (extraction "flow"): the page number comes first or is missing.
FLOW_HEADER_RE = re.compile(r"^(?:\d{1,3}\s+)?Laws of the Game 2026/27\s*\|[^\n]*$", re.M)
# Copyright footer plus 'n/101' page counter printed on S2 pages.
FOOTER_S2_RE = re.compile(r"The International Football Association Board 2026.*?theifab\.com\s*\n?\d+/101", re.S)


@dataclass
class Page:
    """
    One printed page of a source document after cleaning (one line of data/processed/pages.jsonl).

    `kind` marks pages that chunking may skip: "content", "contents" (table of contents), "divider"
    (a half page that only says "Law N") or "blank" (fewer than 15 words).
    """
    source_id: str
    page: int                 # printed page number (S1) or PDF page number (S2, S3)
    law: str                  # "Law 11", "About the Laws", "Notes and modifications", "Contents", ""
    law_title: str            # e.g. "Offside"
    text: str                 # cleaned text
    kind: str = "content"     # content | contents | divider | blank


@dataclass
class Chunk:
    """
    One retrievable passage.

    `pages` lists the printed pages the passage covers and is what gold labels are matched against.
    `text` is quoted in answers; `index_text` is what the retrievers and reranker see (it may carry a
    heading prefix). `law`, `law_title` and `section` are empty when unknown (S2, S3).
    """
    chunk_id: str
    source_id: str
    pages: list[int]
    law: str
    law_title: str
    section: str              # e.g. "2. Offside offence" or ""
    text: str                 # text shown to the user / used for extractive answer
    index_text: str = ""      # text used for retrieval (text, optionally with heading context)
    kind: str = "content"

    @property
    def citation(self) -> str:
        """
        Human-readable source reference, e.g. "S1, Law 11 – Offside, §2, pp. 109-110".

        Known quirk: S2 chunks have a section heading but no Law, which yields a doubled comma
        ("S2, , What are ..."). S2 is not in the final index.
        """
        pg = f"p. {self.pages[0]}" if len(self.pages) == 1 else f"pp. {self.pages[0]}-{self.pages[-1]}"
        loc = self.law + (f" – {self.law_title}" if self.law_title else "")
        if self.section:
            loc += f", §{self.section.split('.')[0]}" if re.match(r"\d+\.", self.section) else f", {self.section}"
        return f"{self.source_id}, {loc}, {pg}" if loc.strip() else f"{self.source_id}, {pg}"


# ----------------------------------------------------------------------------- extraction
def _clean_half(text: str, page_no: int) -> tuple[str, str, str]:
    """Remove running header / page number noise. Returns (text, section_label, title)."""
    section, title = "", ""
    m = HEADER_RE.search(text)
    if m:
        section, title = m.group("sec").strip(), (m.group("title") or "").strip()
        text = text[: m.start()] + text[m.end():]
    lines = text.splitlines()
    out = []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s == str(page_no):
            continue
        # left-half page numbers are glued to the first words of the last line ("34 player for two ...")
        if i == len(lines) - 1 and re.match(rf"^{page_no}\s+\S", s):
            s = re.sub(rf"^{page_no}\s+", "", s)
        out.append(s)
    text = "\n".join(out)
    text = re.sub(r"-\n(?=[a-z])", "", text)          # re-join hyphenated words
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text).strip()
    return text, section, title


def _clean_flow(text: str, page_no: int) -> str:
    """
    Clean the body text of an S1 half page extracted in PDF reading order (extraction "flow").

    Removes the running header (whose page number comes first or is missing in this order), then
    applies the same cleaning as `_clean_half`. Bullets come out at the end of the previous line
    ("after: •\\nit has ..."), so each is moved to the start of the item it belongs to.
    """
    text = FLOW_HEADER_RE.sub("", text)
    text = re.sub(rf"^{page_no}\s*\n", "", text.strip())   # page number printed before the text
    text = re.sub(r"[ \t]*•[ \t]*\n[ \t]*", "\n• ", text)  # dangling bullet -> start of the next line
    return _clean_half(text, page_no)[0]


def _law_from_label(section: str) -> tuple[str, str]:
    """Map a header label to (law, title): "Law 11" is kept as a Law; other labels are returned as section names."""
    m = re.match(r"Law\s+(\d+)$", section.strip())
    return (f"Law {m.group(1)}", "") if m else (section.strip(), "")


def _scrambled(line_text: str, flow_text: str) -> list[str]:
    """Words of 5+ letters in the line-sorted text that never occur in the same page's reading-order text."""
    known = set(re.findall(r"[a-z]+", flow_text.lower()))
    return [w for w in re.findall(r"[A-Za-z]{5,}", line_text) if w.lower() not in known]


def _split_merged_line(chars: list[dict], main_font: str) -> list[str]:
    """
    Pull apart one line whose letters come from two printed lines (error-driven change 7).

    The two lines always differ in font (body text vs a bold margin label, an italic footnote...), so the
    characters are grouped by font; groups that sit side by side without overlapping (an inline bold
    word, a bullet) are joined back together. Rotated diagram labels are dropped. The group in the page's
    main font comes first, so the body sentence continues before the inserted label.
    """
    groups: dict = {}
    for ch in chars:
        if ch["text"].strip() and ch["upright"]:
            groups.setdefault(ch["fontname"], []).append(ch)
    gs = [sorted(v, key=lambda c: c["x0"]) for v in groups.values()]
    joined = True
    while joined and len(gs) > 1:
        joined = False
        for i in range(len(gs)):
            for j in range(i + 1, len(gs)):
                a, b = gs[i], gs[j]
                if a[-1]["x1"] <= b[0]["x0"] + 0.5 or b[-1]["x1"] <= a[0]["x0"] + 0.5:
                    gs[i] = sorted(a + b, key=lambda c: c["x0"])
                    del gs[j]
                    joined = True
                    break
            if joined:
                break
    out = []
    for cs in gs:
        text = chars_to_text(cs, x_tolerance=1)        # word gaps in these lines are ~2.4 pt, under the default 3
        if text.strip(" •*"):
            share_main = sum(c["fontname"] == main_font for c in cs) / len(cs)
            out.append((-share_main, cs[0]["x0"], text))
    return [t for *_, t in sorted(out)]


def _repair_lines(crop, flow_text: str) -> str:
    """Line-sorted text of a half page with every interleaved line replaced by its separated lines."""
    raw = crop.extract_text() or ""
    lines = crop.extract_text_lines(return_chars=True)
    if "\n".join(l["text"] for l in lines) != raw:   # line grouping differs: keep the original text
        return raw
    main_font = Counter(c["fontname"] for c in crop.chars).most_common(1)[0][0] if crop.chars else ""
    out = []
    for l in lines:
        out += _split_merged_line(l["chars"], main_font) if _scrambled(l["text"], flow_text) else [l["text"]]
    return "\n".join(out)


def extract_s1(path: Path, flow: bool | str = False) -> list[Page]:
    """
    Extract S1, the double-page Laws PDF, as one Page per printed page.

    Each PDF page is cropped into left and right halves; spread n holds printed pages 2n-2 and 2n-1.
    Left halves carry no running header, so the current Law is carried forward from the last header
    or from a preceding "Law N" divider half.

    flow=False ("lines", the M2 frozen-test system): pdfplumber groups characters into lines by their
    vertical position. On some pages two lines that print about 19 pt apart are stored about 1 pt apart,
    so they are merged and their letters interleaved ("Play irnegc einiv ain dga..."); 41 of 373
    final chunks were affected. flow=True keeps the characters in the PDF's own reading order for the
    page text. The header, Law and page kind are still read from the line-sorted text, so the
    metadata is identical in both modes.

    flow="hybrid" (error-driven change 6, tried after the frozen test run): keep the line-sorted text, but
    switch a page to its reading-order text if the line-sorted text contains a word that the
    reading-order text of the same page does not (an interleaved line such as "Tedmispmoriasrsya").

    flow="repair" (error-driven change 7, tried after the frozen test run): keep the line-sorted text and
    repair only the interleaved lines, by separating their characters by font (`_split_merged_line`).
    Every other line is unchanged, so passage boundaries move as little as possible.
    """
    pages: list[Page] = []
    cur_law, cur_title = "", ""
    pending_divider = None
    with pdfplumber.open(path) as pdf:
        for n, pg in enumerate(pdf.pages, start=1):
            W, H = pg.width, pg.height
            for half, box, page_no in (("L", (0, 0, W / 2, H), 2 * n - 2), ("R", (W / 2, 0, W, H), 2 * n - 1)):
                if page_no < 1:
                    continue
                crop = pg.crop(box)
                raw = (crop.extract_text() or "").strip()
                text, section, title = _clean_half(raw, page_no)
                dm = re.match(r"^Law\s*\n?\s*(\d+)\s*$", text)
                if dm:                                   # "Law\n9" divider half
                    pending_divider = f"Law {dm.group(1)}"
                    pages.append(Page("S1", page_no, pending_divider, "", "", "divider"))
                    continue
                if section:
                    cur_law, _ = _law_from_label(section)
                    cur_title = title
                elif pending_divider:
                    cur_law = pending_divider
                pending_divider = None
                kind = "content"
                if len(text.split()) < 15:
                    kind = "blank"
                elif cur_law == "Contents" or text.startswith("Contents"):
                    kind = "contents"
                if flow == "repair":                     # metadata above comes from the original text
                    text = _clean_half(_repair_lines(crop, crop.extract_text(use_text_flow=True) or "").strip(), page_no)[0]
                elif flow:
                    ftext = _clean_flow(crop.extract_text(use_text_flow=True) or "", page_no)
                    if flow != "hybrid" or _scrambled(text, ftext):
                        text = ftext
                pages.append(Page("S1", page_no, cur_law, cur_title, text, kind))
    return pages


def extract_simple(path: Path, source_id: str) -> list[Page]:
    """
    Extract a single-page-layout PDF (S2, S3), one Page per PDF page.

    Removes the S2 footer and banner and re-joins hyphenated words. S2 pages 1 (cover) and 2
    (contents) are marked so that chunking can drop them. No Law metadata is assigned.
    """
    pages = []
    with pdfplumber.open(path) as pdf:
        for n, pg in enumerate(pdf.pages, start=1):
            text = pg.extract_text() or ""
            text = FOOTER_S2_RE.sub(" ", text)
            text = re.sub(r"The International Football Association Board 2026.*?theifab\.com", " ", text)
            text = re.sub(r"^\s*\d+/101\s*$", " ", text, flags=re.M)
            text = re.sub(r"FOOTBALL\s+RULES\s+SIMPLIFIED\s+LAWS OF THE GAME", " ", text)
            text = re.sub(r"-\n(?=[a-z])", "", text)
            text = re.sub(r"[ \t]+", " ", text)
            text = re.sub(r"\n{2,}", "\n", text).strip()
            kind = "content" if len(text.split()) >= 15 else "blank"
            if source_id == "S2" and n <= 2:
                kind = "contents" if n == 2 else "blank"
            pages.append(Page(source_id, n, "", "", text, kind))
    return pages


def ensure_sources() -> None:
    """
    Download each source PDF that is missing from data/corpus/ (about 26 MB in total). Files already there are left alone.

    Needs the network only while a PDF is missing. A download is kept only if its SHA-256 matches; otherwise it is
    deleted and an error says which file to fetch by hand.
    """
    import certifi
    for sid, src in SOURCES.items():
        dest = CORPUS_DIR / src["file"]
        if dest.exists():
            continue
        CORPUS_DIR.mkdir(parents=True, exist_ok=True)
        part = dest.with_suffix(".part")
        print(f"{sid}: {src['file']} is missing, downloading it from {src['url']}")
        try:
            req = urllib.request.Request(src["url"], headers={"User-Agent": "python-urllib"})
            with urllib.request.urlopen(req, timeout=60, context=ssl.create_default_context(cafile=certifi.where())) as r, part.open("wb") as f:
                shutil.copyfileobj(r, f)
            if hashlib.sha256(part.read_bytes()).hexdigest() != src["sha256"]:
                raise ValueError("the downloaded file is not the expected edition (SHA-256 differs)")
            part.replace(dest)
        except (OSError, ValueError) as e:
            part.unlink(missing_ok=True)
            raise RuntimeError(f"Could not get {src['file']}: {e}. Run `python -m src.chatbot.data` once with the network on, "
                               f"or download {src['url']} and save it as {dest}.") from e


def build_pages(force: bool = False, extraction: str = "lines") -> list[Page]:
    """
    Return all pages of all sources, using data/processed/pages.jsonl (pages_flow.jsonl) as a cache.

    extraction: "lines" (default, the M2 frozen-test system) or "flow" (S1 page text in PDF reading
    order, see `extract_s1`); set by `chunking.extraction` in the config. S2 and S3 are the same in both.
    Pass force=True (or run `python -m src.chatbot.data`) after changing any extraction code or PDF;
    otherwise the old cache is silently reused.
    """
    if extraction not in ("lines", "flow", "hybrid", "repair"):
        raise ValueError(f"unknown extraction {extraction!r}")
    cache = PROC_DIR / {"lines": "pages.jsonl", "flow": "pages_flow.jsonl", "hybrid": "pages_hybrid.jsonl",
                      "repair": "pages_repair.jsonl"}[extraction]
    if cache.exists() and not force:
        return [Page(**json.loads(l)) for l in cache.read_text().splitlines()]
    ensure_sources()
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    pages: list[Page] = []
    pages += extract_s1(CORPUS_DIR / SOURCES["S1"]["file"], flow={"lines": False, "flow": True, "hybrid": "hybrid", "repair": "repair"}[extraction])
    pages += extract_simple(CORPUS_DIR / SOURCES["S2"]["file"], "S2")
    pages += extract_simple(CORPUS_DIR / SOURCES["S3"]["file"], "S3")
    cache.write_text("\n".join(json.dumps(asdict(p), ensure_ascii=False) for p in pages))
    return pages


# ----------------------------------------------------------------------------- chunking
def _words(s: str) -> int:
    """Whitespace-separated word count."""
    return len(s.split())


def _split_long(text: str, max_words: int, overlap: int) -> list[str]:
    """
    Split text into pieces of at most `max_words` words, cutting at sentence punctuation or line breaks.

    The next piece starts with the last whole units of the previous one, up to `overlap` words.
    A single unit longer than `max_words` is not cut, so a piece can exceed the limit.
    """
    units = [u.strip() for u in re.split(r"(?<=[.!?:;])\s+|\n", text) if u.strip()]
    pieces, buf = [], []
    for u in units:
        if buf and _words(" ".join(buf + [u])) > max_words:
            pieces.append(" ".join(buf))
            keep, c = [], 0
            for prev in reversed(buf):
                c += _words(prev)
                if c > overlap:
                    break
                keep.insert(0, prev)
            buf = keep
        buf.append(u)
    if buf:
        pieces.append(" ".join(buf))
    return pieces


def chunk_fixed(pages: list[Page], max_words: int = 150, overlap: int = 30, drop_kinds=("blank", "divider")) -> list[Chunk]:
    """Baseline / M1-style chunking: sentence-aware fixed-size chunks within one printed page."""
    out = []
    for p in pages:
        if p.kind in drop_kinds:
            continue
        for i, t in enumerate(_split_long(p.text, max_words, overlap)):
            out.append(Chunk(f"{p.source_id}-p{p.page:03d}-f{i:02d}", p.source_id, [p.page], p.law, p.law_title, "", t, t, p.kind))
    return out


# A numbered sub-heading on its own line, e.g. '2. Offside offence' (heading text limited to about 80 characters).
SECTION_RE = re.compile(r"^(?P<num>\d{1,2})\.\s+(?P<head>[A-Z][^\n]{1,80})$")


def chunk_sections(pages: list[Page], max_words: int = 220, overlap: int = 30,
                   drop_kinds=("blank", "divider", "contents"), heading_context: bool = True, section_gap: int = 1) -> list[Chunk]:
    """
    Structure-aware chunking.

    S1: the text of consecutive pages of one Law is joined (remembering the page of every line) and cut at
    numbered sub-headings ("1. Ball out of play"); long sections are split into <= max_words pieces.
    S2: cut at question headings. S3: each page's paragraphs are joined into one block, then split by length.

    section_gap: how far the next heading number may jump. 1 requires consecutive numbers; 3 tolerates
    up to two headings lost to extraction noise.

    Caveat: the page list of a *split* S1 section is estimated from word offsets (it assumes the full
    overlap was repeated), so its first or last page can be off by one near a page break.
    """
    out: list[Chunk] = []
    # ---- S1: group consecutive content pages by Law
    s1 = [p for p in pages if p.source_id == "S1" and p.kind not in drop_kinds]
    groups: list[list[Page]] = []
    for p in s1:
        if groups and groups[-1][0].law == p.law:
            groups[-1].append(p)
        else:
            groups.append([p])
    for grp in groups:
        law, title = grp[0].law, next((p.law_title for p in grp if p.law_title), "")
        lines: list[tuple[int, str]] = [(p.page, ln) for p in grp for ln in p.text.splitlines() if ln.strip()]
        sections: list[tuple[str, list[tuple[int, str]]]] = [("", [])]
        expected = 1
        for pg, ln in lines:
            m = SECTION_RE.match(ln.strip())
            if m and expected <= int(m.group("num")) < expected + section_gap:
                # section_gap > 1 tolerates a missed heading (sidebar text glued to it by the PDF extraction)
                sections.append((f"{m.group('num')}. {m.group('head').strip()}", [(pg, ln)]))
                expected = int(m.group("num")) + 1
            else:
                sections[-1][1].append((pg, ln))
        for si, (sec, sl) in enumerate(sections):
            if not sl:
                continue
            body = "\n".join(l for _, l in sl)
            pieces = _split_long(body, max_words, overlap) if _words(body) > max_words else [body.replace("\n", " ")]
            # page span of each piece: locate by words consumed
            all_words = [(pg, w) for pg, l in sl for w in l.split()]
            pos = 0
            for pi, piece in enumerate(pieces):
                n = max(1, _words(piece))
                span = all_words[pos:pos + n] or all_words[-1:]
                pg_list = sorted({pg for pg, _ in span})
                step = max(1, n - overlap) if len(pieces) > 1 else n
                pos += step
                pg_all = pg_list
                cid = f"S1-{law.replace(' ', '')}-s{si:02d}-{pi:02d}"
                head = f"{law} – {title}" + (f" – {sec}" if sec else "")
                idx_text = f"{head}. {piece}" if heading_context else piece
                out.append(Chunk(cid, "S1", pg_all, law, title, sec, piece, idx_text, "content"))
    # ---- S2 / S3
    for sid in ("S2", "S3"):
        for p in (q for q in pages if q.source_id == sid and q.kind not in drop_kinds):
            blocks = _split_qa(p.text) if sid == "S2" else _split_paragraphs(p.text)
            for bi, (head, body) in enumerate(blocks):
                text = (head + "\n" + body).strip() if head else body
                for pi, piece in enumerate(_split_long(text, max_words, overlap) if _words(text) > max_words else [text]):
                    cid = f"{sid}-p{p.page:03d}-b{bi:02d}-{pi:02d}"
                    idx_text = f"{head}. {piece}" if (heading_context and head and not piece.startswith(head)) else piece
                    out.append(Chunk(cid, sid, [p.page], "", "", head[:80], piece.replace("\n", " "), idx_text.replace("\n", " "), "content"))
    return out


# S2 is written as question headings followed by answers; a heading is a whole line starting with a question word.
QA_Q_RE = re.compile(r"^(What|How|Who|When|Where|Why|Which|Is|Are|Can|Does|Do|Should|Will)\b[^\n]*\?\s*$")


def _split_qa(text: str) -> list[tuple[str, str]]:
    """Split an S2 page into (question heading, answer text) blocks; text before the first heading gets ""."""
    blocks, head, buf = [], "", []
    for ln in text.splitlines():
        if QA_Q_RE.match(ln.strip()):
            if buf or head:
                blocks.append((head, " ".join(buf)))
            head, buf = ln.strip(), []
        else:
            buf.append(ln.strip())
    if buf or head:
        blocks.append((head, " ".join(buf)))
    return [(h, b) for h, b in blocks if (h + b).strip()]


def _split_paragraphs(text: str) -> list[tuple[str, str]]:
    """Return an S3 page as at most one block ("", all paragraphs joined); length splitting happens in the caller."""
    paras = [p.strip() for p in re.split(r"\n(?=[A-Z0-9•])", text) if p.strip()]
    return [("", " ".join(paras))] if paras else []


def build_chunks(pages: list[Page], strategy: str = "section", **kw) -> list[Chunk]:
    """
    Chunk pages with the chosen strategy ("fixed" or "section"; any other value means "section").

    Keyword arguments the strategy does not accept are ignored, so one config block can drive both.
    """
    if strategy == "fixed":
        return chunk_fixed(pages, **{k: v for k, v in kw.items() if k in ("max_words", "overlap", "drop_kinds")})
    return chunk_sections(pages, **{k: v for k, v in kw.items() if k in ("max_words", "overlap", "drop_kinds", "heading_context", "section_gap")})


if __name__ == "__main__":
    build_pages(force=True, extraction="flow")
    build_pages(force=True, extraction="hybrid")
    build_pages(force=True, extraction="repair")
    pgs = build_pages(force=True)
    from collections import Counter
    print(Counter((p.source_id, p.kind) for p in pgs))
    ch = build_chunks(pgs, "section")
    print(len(ch), "section chunks;", len(build_chunks(pgs, "fixed")), "fixed chunks")
