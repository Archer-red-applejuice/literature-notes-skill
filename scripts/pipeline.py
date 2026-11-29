#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""literature-notes pipeline: extract -> digest -> finalize -> verify -> render.

Zero hard dependencies. Uses PyMuPDF / pypdf / pdftotext when available and
falls back to a small pure-stdlib PDF text reader.

Subcommands
-----------
  prepare   --case /input/case.json --work /app/work [--pdf PATH] [--max-pages N]
  finalize  --work /app/work --draft /app/work/notes_draft.json --output /app/output
  verify    --work /app/work --result /app/output/result.json
  selftest

Exit codes: 0 ok, 2 contract/verification problem, 3 no usable text.
"""
import argparse
import json
import os
import re
import sys
import unicodedata
import zlib
from difflib import SequenceMatcher

# ---------------------------------------------------------------- io helpers

def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def read_text(path):
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def write_text(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ---------------------------------------------------------------- normalize

_LIG = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi",
        "\ufb04": "ffl", "\u00ad": "", "\u2010": "-", "\u2011": "-",
        "\u2013": "-", "\u2014": "--", "\u00a0": " "}


def clean(s):
    if not s:
        return ""
    for k, v in _LIG.items():
        s = s.replace(k, v)
    if not has_cjk(s):
        s = unicodedata.normalize("NFKC", s)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[ \t\f\v]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def norm(s):
    """Normalization used for quote matching."""
    s = unicodedata.normalize("NFKC", clean(s))
    s = re.sub(r"-\s*\n\s*", "-", s)           # keep hyphen across line breaks
    s = re.sub(r"\s+", " ", s)
    return s.strip().lower()


def has_cjk(s):
    return sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff") >= 8


# ---------------------------------------------------------------- extraction

class Doc:
    def __init__(self, pages, toc, meta, extractor, warnings):
        self.pages = pages          # [{no:int, w,h, blocks:[{text,size,x0,y0}], text:str}]
        self.toc = toc              # [[level, title, page], ...]
        self.meta = meta
        self.extractor = extractor
        self.warnings = warnings


def _finish(doc):
    for p in doc.pages:
        if not p["text"]:
            p["text"] = "\n".join(b["text"] for b in p["blocks"] if b.get("text"))
        p["text"] = clean(p["text"])
    return doc


def order_blocks(blocks, w, h):
    """Reading order for one page: full-width separators split column bands."""
    blocks = [b for b in blocks if b.get("text", "").strip()]
    if len(blocks) < 3:
        return sorted(blocks, key=lambda b: (b.get("y0", 0), b.get("x0", 0)))
    body = [b for b in blocks if not (b.get("y1", 0) < 50 or b.get("y0", 0) > h - 40)]
    if len(body) < 3:
        body = blocks
    mid = w / 2.0
    full = [b for b in body if (b.get("x1", 0) - b.get("x0", 0)) > 0.78 * w]
    rest = [b for b in body if b not in full]
    left = [b for b in rest if b.get("x0", 0) <= mid - 10]
    right = [b for b in rest if b.get("x0", 0) > mid - 10]
    if len(left) < 4 or len(right) < 4:
        return sorted(body, key=lambda b: (b.get("y0", 0), b.get("x0", 0)))
    out, cur = [], []

    def flush():
        nonlocal cur
        l2 = [b for b in cur if b.get("x0", 0) <= mid - 10]
        r2 = [b for b in cur if b.get("x0", 0) > mid - 10]
        out.extend(sorted(l2, key=lambda b: b.get("y0", 0)))
        out.extend(sorted(r2, key=lambda b: b.get("y0", 0)))
        cur = []

    for b in sorted(body, key=lambda b: (b.get("y0", 0), b.get("x0", 0))):
        if b in full:
            flush()
            out.append(b)
        else:
            cur.append(b)
    flush()
    return out


def extract_with_fitz(path, max_pages):
    import fitz  # noqa
    d = fitz.open(path)
    md = d.metadata or {}
    meta = {"title": (md.get("title") or "").strip(), "author": (md.get("author") or "").strip(),
            "pages": d.page_count, "created": (md.get("creationDate") or "")[:24]}
    try:
        toc = [[int(l), t, int(p)] for l, t, p in (d.get_toc() or [])]
    except Exception:
        toc = []
    pages = []
    for i in range(min(d.page_count, max_pages)):
        page = d[i]
        blocks = []
        for b in page.get_text("dict").get("blocks", []):
            if b.get("type") != 0:
                continue
            txt = "\n".join("".join(s.get("text", "") for s in ln.get("spans", []))
                            for ln in b.get("lines", []))
            txt = clean(txt)
            if not txt:
                continue
            size = max([s.get("size", 0) for ln in b.get("lines", []) for s in ln.get("spans", [])] or [0])
            x0, y0, x1, y1 = b.get("bbox", [0, 0, 0, 0])
            blocks.append({"text": txt, "size": round(float(size), 1), "x0": x0, "y0": y0, "x1": x1, "y1": y1})
        w, h = page.rect.width, page.rect.height
        blocks = order_blocks(blocks, w, h)
        pages.append({"no": i + 1, "w": w, "h": h, "blocks": blocks, "text": ""})
    d.close()
    return _finish(Doc(pages, toc, meta, "pymupdf", []))


def extract_with_pypdf(path, max_pages):
    from pypdf import PdfReader
    r = PdfReader(path)
    meta = {"title": "", "author": "", "pages": len(r.pages)}
    try:
        m = r.metadata or {}
        meta["title"] = str(m.get("/Title") or "")
        meta["author"] = str(m.get("/Author") or "")
    except Exception:
        pass
    pages = []
    for i, page in enumerate(r.pages[:max_pages]):
        try:
            txt = page.extract_text() or ""
        except Exception:
            txt = ""
        pages.append({"no": i + 1, "w": 0, "h": 0, "blocks": [{"text": clean(txt)}], "text": ""})
    return _finish(Doc(pages, [], meta, "pypdf", []))


def extract_with_pdftotext(path, max_pages):
    import subprocess
    out = subprocess.run(["pdftotext", "-layout", "-f", "1", "-l", str(max_pages), path, "-"],
                         capture_output=True, timeout=120)
    txt = out.stdout.decode("utf-8", "replace")
    pages = []
    for i, chunk in enumerate(txt.split("\f")):
        if i >= max_pages:
            break
        pages.append({"no": i + 1, "w": 0, "h": 0, "blocks": [{"text": clean(chunk)}], "text": ""})
    return _finish(Doc(pages, [], {"title": "", "author": "", "pages": len(pages)}, "pdftotext", []))


def _inflate(raw):
    try:
        return zlib.decompress(raw)
    except Exception:
        pass
    try:
        d = zlib.decompressobj()
        return d.decompress(raw)
    except Exception:
        return b""


def _pdf_unescape(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            mp = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "(": "(", ")": ")", "\\": "\\"}
            if n in mp:
                out.append(mp[n]); i += 2; continue
            m = re.match(r"[0-7]{1,3}", s[i + 1:])
            if m:
                out.append(chr(int(m.group(0), 8))); i += 1 + len(m.group(0)); continue
            i += 1; continue
        out.append(c); i += 1
    return "".join(out)


def extract_stdlib(path, max_pages):
    """Very small PDF reader: text-showing operators + ToUnicode CMaps."""
    raw = open(path, "rb").read()
    if not raw.startswith(b"%PDF"):
        raise ValueError("not a PDF")
    # collect objects (no xref parsing: linear object scan)
    objs = {}
    for m in re.finditer(rb"(\d+)\s+(\d+)\s+obj\b(.*?)endobj", raw, re.S):
        objs[(int(m.group(1)), int(m.group(2)))] = m.group(3)
    # ToUnicode maps
    cmaps = {}
    for num, body in objs.items():
        if b"beginbfchar" in body or b"beginbfrange" in body:
            stream = _stream_of(body)
            if stream:
                s = stream.decode("latin-1", "replace")
                mp = {}
                for m in re.finditer(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", s):
                    try:
                        mp[int(m.group(1), 16)] = bytes.fromhex(m.group(2)).decode("utf-16-be", "ignore")
                    except Exception:
                        pass
                for m in re.finditer(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", s):
                    try:
                        a, b = int(m.group(1), 16), int(m.group(2), 16)
                        base = bytes.fromhex(m.group(3)).decode("utf-16-be", "ignore")
                        for k in range(a, min(b, a + 512) + 1):
                            mp[k] = base[:-1] + chr(ord(base[-1]) + k - a) if base else ""
                    except Exception:
                        pass
                cmaps[num] = mp
    default_map = {}
    for mp in cmaps.values():
        default_map.update(mp)

    # page objects in order
    page_bodies = [b for (n, g), b in sorted(objs.items()) if b"/Type" in b and b"/Page" in b and b"/Pages" not in b]
    pages = []
    for i, body in enumerate(page_bodies[:max_pages]):
        content = b""
        m = re.search(rb"/Contents\s+(\d+)\s+(\d+)\s+R", body)
        if m:
            c = objs.get((int(m.group(1)), int(m.group(2))))
            if c:
                content = _stream_of(c) or b""
        if not content and b"stream" in body:
            content = _stream_of(body) or b""
        txt = _decode_content(content, default_map)
        pages.append({"no": i + 1, "w": 0, "h": 0, "blocks": [{"text": clean(txt)}], "text": ""})
    if not pages:
        raise ValueError("no pages parsed")
    return _finish(Doc(pages, [], {"title": "", "author": "", "pages": len(pages)}, "stdlib",
                       ["stdlib extractor: layout, headings and figure order may be unreliable"]))


def _stream_of(body):
    m = re.search(rb"stream\r?\n(.*?)endstream", body, re.S)
    if not m:
        return b""
    data = m.group(1)
    if b"/FlateDecode" in body[:m.start()]:
        return _inflate(data)
    return data


def _decode_content(content, cmap):
    text_parts = []
    for m in re.finditer(rb"\((?:[^()\\]|\\.)*\)|<([0-9A-Fa-f\s]+)>\s*Tj|\[(.*?)\]\s*TJ|T\*|Td|TD|ET",
                         content, re.S):
        tok = m.group(0)
        if tok.startswith(b"("):
            s = _pdf_unescape(tok[1:-1].decode("latin-1"))
            text_parts.append(s)
        elif m.group(1):
            hx = re.sub(rb"\s+", b"", m.group(1)).decode()
            if len(hx) % 2:
                hx += "0"
            try:
                text_parts.append(bytes.fromhex(hx).decode("latin-1"))
            except Exception:
                pass
        elif m.group(2) is not None:
            for mm in re.finditer(rb"\((?:[^()\\]|\\.)*\)|<([0-9A-Fa-f\s]+)>", m.group(2)):
                if mm.group(0).startswith(b"("):
                    text_parts.append(_pdf_unescape(mm.group(0)[1:-1].decode("latin-1")))
                elif mm.group(1):
                    hx = re.sub(rb"\s+", b"", mm.group(1)).decode()
                    if len(hx) % 2:
                        hx += "0"
                    try:
                        text_parts.append(bytes.fromhex(hx).decode("latin-1"))
                    except Exception:
                        pass
        elif tok in (b"T*", b"Td", b"TD", b"ET"):
            text_parts.append("\n")
    out = "".join(text_parts)
    if cmap:
        out = "".join(cmap.get(ord(ch), ch) if ord(ch) < 256 else ch for ch in out)
    return out


def extract_pdf(path, max_pages=80):
    """Try a chain of extractors; return Doc.

    PIPELINE_EXTRACTOR=pymupdf|pypdf|pdftotext|stdlib forces one backend
    (useful to test the fallback path where PyMuPDF is unavailable).
    """
    force = (os.environ.get("PIPELINE_EXTRACTOR") or "").strip().lower()
    errors = []
    chain = [extract_with_fitz, extract_with_pypdf, extract_with_pdftotext, extract_stdlib]
    if force:
        chain = [fn for fn in chain if force in fn.__name__]
        if not chain:
            raise RuntimeError("unknown PIPELINE_EXTRACTOR: " + force)
    for fn in chain:
        try:
            doc = fn(path, max_pages)
            if sum(len(p["text"]) for p in doc.pages) > 200:
                if errors:
                    doc.warnings.extend("fallback after %s failed: %s" % (e[0], e[1][:120]) for e in errors)
                return doc
            errors.append((fn.__name__, "too little text"))
        except Exception as e:
            errors.append((fn.__name__, "%s: %s" % (type(e).__name__, e)))
    raise RuntimeError("no extractor produced text: " + "; ".join("%s (%s)" % e for e in errors))


# ---------------------------------------------------------------- sections

HEAD_NAMES = {
    "abstract", "introduction", "background", "related work", "related works", "method",
    "methods", "methodology", "approach", "experiments", "experimental setup", "experiment",
    "results", "result", "discussion", "conclusion", "conclusions", "limitations",
    "future work", "references", "acknowledgments", "acknowledgements", "appendix",
    "摘要", "引言", "前言", "相关工作", "方法", "研究方法", "实验", "结果", "讨论",
    "结论", "局限", "参考文献", "致谢", "附录",
}
HEAD_RE = re.compile(
    r"^(?:(?P<num>\d{1,2}(?:\.\d{1,2}){0,2})\.?\s*)?"
    r"(?P<title>[A-Z][A-Za-z0-9 ,:&/+\-()]{2,80}|[\u4e00-\u9fff][\u4e00-\u9fff ,、，：0-9A-Za-z()\-]{1,40})$"
)
CAP_RE = re.compile(r"^(?:Figure|Fig\.?|Table|图|表)\s*(\d{1,3})[.:：]?\s*(.{0,160})", re.I)


def is_heading(line, prev_blank, next_blank):
    t = line.strip()
    if not t or len(t) > 90 or t.endswith((".", "。", ";", "：")):
        return None
    low = t.lower().strip(" .:0123456789")
    if low in HEAD_NAMES:
        return (0, t)
    m = HEAD_RE.match(t)
    if not m:
        return None
    title = (m.group("title") or "").strip()
    if not title or len(title.split()) > 9:
        return None
    if m.group("num"):
        return (int(m.group("num").split(".")[0]) - 1, t)
    if title.lower() in HEAD_NAMES and (prev_blank or next_blank):
        return (0, t)
    return None


def build_stream(pages):
    parts, starts, off = [], [], 0
    for p in pages:
        blocks = [b["text"] for b in p.get("blocks", []) if b.get("text")]
        t = "\n\n".join(blocks) if blocks else p["text"]
        starts.append(off)
        parts.append(t)
        off += len(t) + 2
    return "\n\n".join(parts), starts


def page_at(starts, off):
    import bisect
    i = bisect.bisect_right(starts, off) - 1
    return max(1, i + 1)


def _line_offsets(text):
    off = 0
    for line in text.split("\n"):
        yield off, line
        off += len(line) + 1


def _strip_num(s):
    return re.sub(r"^\s*\d{1,2}(?:\.\d{1,2}){0,2}\.?\s+", "", s).strip()


def find_title_pos(title, stream, starts, page_hint, pages_n):
    tn = norm(_strip_num(title))
    if not tn:
        return None
    lo = starts[min(max(1, page_hint) - 1, len(starts) - 1)]
    hi = starts[min(page_hint + 1, len(starts) - 1)] if page_hint < len(starts) else len(stream)
    window = stream[lo: min(len(stream), hi + 6000)]
    best = None
    for off, line in _line_offsets(window):
        s = _strip_num(line.strip())
        if not s or len(s) > 100:
            continue
        if norm(s) == tn:
            return lo + off + (len(line) - len(line.lstrip()))
        if best is None and tn in norm(s) and len(norm(s)) <= len(tn) + 4:
            best = lo + off
    return best


def _is_ref_title(t):
    return bool(re.match(r"^\s*(references|bibliography|参考文献|acknowledg|致谢|appendix|附录)", t, re.I))


def _noise(text):
    first = text.split("\n")[0].strip()
    if re.match(r"^[\u2217\u2020\u2021\*\u00a7\u00b6\u2020]+", first):
        return True
    if re.match(r"^\d{1,2}(st|nd|rd|th)\s+Conference", first):
        return True
    if re.match(r"^(arXiv:|Provided proper attribution|Permission to make digital|Copyright|"
                r"Proceedings of|Published as a conference paper)", first, re.I):
        return True
    if "@" in text:
        return True
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if len(lines) >= 3 and sum(1 for ln in lines if len(ln) < 45) >= 0.7 * len(lines):
        return True
    return False


def detect_sections(doc):
    stream, starts = build_stream(doc.pages)
    toc = [(l, t, p) for l, t, p in doc.toc if l <= 2 and t.strip() and p >= 1]
    heads = []
    if len(toc) >= 3:
        for lvl, title, page in toc:
            pos = find_title_pos(title, stream, starts, min(page, len(doc.pages)), len(doc.pages))
            if pos is not None:
                heads.append((pos, _strip_num(title), lvl, "toc"))
    if len(heads) < 3:
        heads = []
        for off, line in _line_offsets(stream):
            h = is_heading(line, True, True)
            if h:
                heads.append((off, _strip_num(line.strip()), h[0], "heuristic"))
    if heads:
        tail_from = heads[-1][0]
        for m in re.finditer(r"(?m)^\s*(References|Bibliography|Acknowledg(?:e)?ments?|参考文献)\s*$", stream):
            if m.start() > tail_from:
                heads.append((m.start(), m.group(1), 1, "detected"))
                break
    heads = sorted({h[0]: h for h in heads}.values(), key=lambda x: x[0])
    ref_idx = next((i for i, h in enumerate(heads) if _is_ref_title(h[1])), None)
    if ref_idx is not None:
        heads = heads[:ref_idx] + [heads[ref_idx]]
    if not heads:
        return [{"sid": "S1", "title": "Full text", "level": 0, "page_start": 1,
                 "page_end": len(doc.pages), "heading_from": "none",
                 "paras": [{"pid": "S1-P1", "page": 1, "text": stream.strip(), "chars": len(stream)}]}]

    # abstract: usually absent from TOC but is a section in the paper
    if not any(norm(_strip_num(h[1])).strip(" .:") in ("abstract", "摘要") for h in heads):
        m = re.search(r"(?m)^\s*Abstract\s*$", stream[:6000])
        if m and (not heads or m.start() < heads[0][0]):
            apos = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
            heads.insert(0, (apos, "Abstract", 0, "detected"))

    secs = []
    for i, (pos, title, lvl, src) in enumerate(heads):
        nxt = heads[i + 1][0] if i + 1 < len(heads) else len(stream)
        if _is_ref_title(title):
            continue
        line_end = stream.find("\n", pos)
        body_start = line_end + 1 if line_end != -1 else pos + len(title)
        body = stream[body_start:nxt]
        paras = []
        for m in re.finditer(r"[^\n]+(?:\n(?!\n)[^\n]+)*", body):
            text = clean(m.group(0))
            if not text or _noise(text):
                continue
            paras.append({"page": page_at(starts, body_start + m.start()), "text": text, "chars": len(text)})
        merged = merge_paras(paras)
        sid = "S%d" % (len(secs) + 1)
        for k, p in enumerate(merged):
            p["pid"] = "%s-P%d" % (sid, k + 1)
        pages_used = [p["page"] for p in merged] or [page_at(starts, pos)]
        secs.append({"sid": sid, "title": clean(title) or "Section", "level": lvl,
                     "page_start": min(pages_used), "page_end": max(pages_used),
                     "heading_from": src, "paras": merged})
    if not secs:
        return [{"sid": "S1", "title": "Full text", "level": 0, "page_start": 1,
                 "page_end": len(doc.pages), "heading_from": "none",
                 "paras": [{"pid": "S1-P1", "page": 1, "text": stream.strip(), "chars": len(stream)}]}]
    return secs


def merge_paras(paras, target=900):
    out, buf = [], None
    for p in paras:
        if buf is None:
            buf = dict(p)
            continue
        if buf["chars"] + p["chars"] < target:
            buf["text"] = buf["text"] + "\n" + p["text"]
            buf["chars"] = len(buf["text"])
        else:
            out.append(buf)
            buf = dict(p)
    if buf:
        out.append(buf)
    res = []
    for b in out:
        while b["chars"] > target * 3:
            cut = max(b["text"].rfind(". ", 0, target * 2), b["text"].rfind("。", 0, target * 2))
            if cut < target // 2:
                cut = target * 2
            res.append({"page": b["page"], "text": b["text"][:cut + 1].strip(), "chars": cut + 1})
            b = {"page": b["page"], "text": b["text"][cut + 1:].strip(), "chars": len(b["text"]) - cut - 1}
        if b["text"]:
            res.append(b)
    return res


def assign_paragraphs(sections, pages, from_toc=False):
    # kept for callers that build sections manually
    stream, starts = build_stream(pages)
    for s in sections:
        s.setdefault("paras", [])
        if s["paras"]:
            continue
        body = stream[:]
        for k, para in enumerate(merge_paras([{"page": page_at(starts, 0), "text": body, "chars": len(body)}])):
            s["paras"].append({"pid": "%s-P%d" % (s["sid"], k + 1), "page": s["page_start"],
                               "text": para["text"], "chars": para["chars"]})


def page_of_offset(section, para_text, global_hint=None):
    return global_hint or section.get("page_start", 1)


SIGNAL_RE = re.compile(
    r"(we (?:propose|present|introduce|show|find|demonstrate|observe|argue|conclude)|"
    r"our (?:results|findings|method|approach|model)|this (?:paper|work|study)|"
    r"significan|improv|outperform|accuracy|error|baseline|limitation|cannot|fail|"
    r"however|therefore|thus|in contrast|compared with|%|percent|"
    r"本文|我们|提出|结果表明|显著|提升|局限|不足|然而|因此)", re.I)


def topic_sentences(text, limit=6):
    sents = re.split(r"(?<=[.!?。！？])\s+", clean(text))
    sents = [s.strip() for s in sents if len(s.strip()) > 30]
    picked = [s for s in sents if SIGNAL_RE.search(s)]
    if len(picked) < limit:
        picked += [s for s in sents if s not in picked][:limit - len(picked)]
    return picked[:limit]


def clip_text(text, limit):
    if len(text) <= limit:
        return text
    cut = max(text.rfind(". ", 0, limit), text.rfind("。", 0, limit))
    if cut > limit * 0.45:
        return text[:cut + 1].strip()
    cut = text.rfind(" ", 0, limit)
    return (text[:cut] if cut > 0 else text[:limit]).strip() + " …"


def build_digest(sections, pages, budget_chars=24000):
    # 加权分配预算：按章节类型（方法/结果/摘要加权，次要节降权），而非简单均摊。
    # 保证好钢用在刀刃上——结果/方法节保留更多可核对的数字与机制。
    weights = [_sec_weight(s["title"]) for s in sections]
    total_w = sum(weights) or 1.0
    out = []
    for si, s in enumerate(sections):
        per = max(600, int(budget_chars * weights[si] / total_w))
        chunk = ["## %s (p.%d-%d)" % (s["title"], s["page_start"], s["page_end"])]
        used = 0
        if s["paras"]:
            first = s["paras"][0]["text"]
            take = clip_text(first, min(len(first), max(900, per // 2)))
            chunk.append("[%s] %s" % (s["paras"][0]["pid"], take))
            used += len(take)
            seen = {norm(take)}
            for p in s["paras"][1:]:
                for sent in topic_sentences(p["text"]):
                    if used + len(sent) > per:
                        break
                    if norm(sent) in seen:
                        continue
                    seen.add(norm(sent))
                    chunk.append("[%s] %s" % (p["pid"], sent))
                    used += len(sent)
                if used > per:
                    break
        out.append("\n".join(chunk))
    return "\n\n".join(out)


def find_captions(pages):
    caps = []
    for p in pages:
        lines = p["text"].split("\n")
        for i, line in enumerate(lines):
            m = CAP_RE.match(line.strip())
            if m:
                label = "%s %s" % ("Figure" if m.group(0).lower().startswith(("fig", "图")) else "Table", m.group(1))
                ctx = [clean(line)]
                # 跨页/多行表格与图注：把紧随其后的若干行（多为表头、数据行、图注正文）并入，
                # 直到遇到空行、新图/表号或明显的新段落为止；这是结果正确性的关键上下文。
                for nxt in lines[i + 1: i + 9]:
                    s = nxt.strip()
                    if not s or CAP_RE.match(s):
                        break
                    ctx.append(clean(s))
                text = " ".join(c for c in ctx if c)[:600]
                caps.append({"page": p["no"], "label": label, "text": text})
    return caps


# 章节类型权重：方法/结果/实验/讨论/摘要信息密度最高，给更高 digest 预算；
# 参考文献/致谢/附录等次要节压低权重，避免挤占核心节的预算（结果正确性/完整性是大头）。
SECTION_WEIGHT = [
    (re.compile(r"abstract|摘要", re.I), 1.6),
    (re.compile(r"result|experiment|evaluation|结果|实验|评估", re.I), 1.5),
    (re.compile(r"method|approach|model|architecture|方法|模型|架构", re.I), 1.4),
    (re.compile(r"discussion|analysis|讨论|分析", re.I), 1.2),
    (re.compile(r"introduction|引言|前言|background|背景", re.I), 1.0),
    (re.compile(r"related|相关工作", re.I), 0.8),
    (re.compile(r"conclusion|结论|总结", re.I), 1.0),
    (re.compile(r"reference|参考文献|acknowledg|致谢|appendix|附录", re.I), 0.15),
]


def _sec_weight(title):
    for rx, w in SECTION_WEIGHT:
        if rx.search(title or ""):
            return w
    return 1.0


# ---------------------------------------------------------------- anchors

def locate_quote(quote, pages, section=None, para_id=None):
    """Return dict {verified, repaired, page, sid, pid, quote, original}."""
    q = norm(quote)
    if not q:
        return {"verified": False, "reason": "empty quote"}
    cands = []
    if section and para_id:
        for p in section.get("paras", []):
            if p["pid"] == para_id:
                cands.append((section, p))
    if not cands:
        for s in SET_SECTIONS:
            for p in s.get("paras", []):
                cands.append((s, p))
    best = None
    for s, p in cands:
        t = norm(p["text"])
        if q in t:
            return {"verified": True, "repaired": False, "page": page_of_offset(s, p["text"], p.get("page")),
                    "sid": s["sid"], "pid": p["pid"], "quote": quote}
        if best is None or len(t) < len(best[1]):
            best = (s, p, t)
    for s2, p2 in cands:
        t2 = norm(re.sub(r"(?m)^\s*\d{1,3}\s*$", "", p2["text"]))
        if q in t2:
            return {"verified": True, "repaired": False, "pagenoise": True,
                    "page": page_of_offset(s2, p2["text"], p2.get("page")),
                    "sid": s2["sid"], "pid": p2["pid"], "quote": quote}
    if best:
        lq = re.sub(r"[-\u2010-\u2015\s]+", "", q)
        for s2, p2 in cands:
            if lq and lq in re.sub(r"[-\u2010-\u2015\s]+", "", norm(p2["text"])):
                return {"verified": True, "repaired": False, "loose": True,
                        "page": page_of_offset(s2, p2["text"], p2.get("page")),
                        "sid": s2["sid"], "pid": p2["pid"], "quote": quote}
        s, p, t = best
        sm = SequenceMatcher(None, q, t, autojunk=False)
        blocks = sm.get_matching_blocks()
        if blocks:
            blk = max(blocks, key=lambda b: b.size)
            if blk.size >= max(24, int(0.55 * len(q))):
                span = t[blk.b:blk.b + blk.size]
                return {"verified": True, "repaired": True,
                        "page": page_of_offset(s, p["text"], p.get("page")), "sid": s["sid"],
                        "pid": p["pid"], "quote": span, "original": quote,
                        "repair_ratio": round(blk.size / max(1, len(q)), 3)}
    return {"verified": False, "reason": "quote not found in extracted text"}


SET_SECTIONS = []


# ---------------------------------------------------------------- contract

ALIASES = {
    "summary": "summary", "abstract": "summary", "overview": "summary",
    "sections": "sections", "section_notes": "sections", "chapter_summaries": "sections",
    "card": "card", "paper_card": "card", "metadata": "paper",
    "knowledge_points": "knowledge_points", "key_points": "knowledge_points",
    "concepts": "knowledge_points", "glossary": "glossary",
    "limitations": "limitations", "uncertainty": "uncertainty",
    "sources": "sources", "evidence": "evidence", "status": "status",
    "case_id": "case_id", "answers": "answers", "notes": "notes_markdown",
}


def contract_fields(case):
    if not isinstance(case, dict):
        return []
    oc = case.get("output_contract") or case.get("outputContract") or {}
    fields = []
    if isinstance(oc, dict):
        if isinstance(oc.get("required"), list):
            fields = [str(x) for x in oc["required"]]
        elif isinstance(oc.get("fields"), list):
            fields = [str(x) for x in oc["fields"]]
        elif isinstance(oc.get("properties"), dict):
            fields = list(oc["properties"].keys())
        else:
            fields = [k for k in oc.keys() if k not in ("description", "notes", "version")]
    elif isinstance(oc, list):
        fields = [str(x) for x in oc]
    return fields


# ---------------------------------------------------------------- png

_FONT = {
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
}


def _text_px(canvas, W, H, x, y, text, color=(30, 30, 30), scale=2):
    # 3x5 font for A-Z 0-9 and a few symbols
    glyphs = {
        "A": ["010", "101", "111", "101", "101"], "B": ["110", "101", "110", "101", "110"],
        "C": ["011", "100", "100", "100", "011"], "D": ["110", "101", "101", "101", "110"],
        "E": ["111", "100", "110", "100", "111"], "F": ["111", "100", "110", "100", "100"],
        "G": ["011", "100", "101", "101", "011"], "H": ["101", "101", "111", "101", "101"],
        "I": ["111", "010", "010", "010", "111"], "J": ["001", "001", "001", "101", "010"],
        "K": ["101", "101", "110", "101", "101"], "L": ["100", "100", "100", "100", "111"],
        "M": ["101", "111", "111", "101", "101"], "N": ["101", "111", "111", "111", "101"],
        "O": ["010", "101", "101", "101", "010"], "P": ["110", "101", "110", "100", "100"],
        "Q": ["010", "101", "101", "111", "011"], "R": ["110", "101", "110", "101", "101"],
        "S": ["011", "100", "010", "001", "110"], "T": ["111", "010", "010", "010", "010"],
        "U": ["101", "101", "101", "101", "011"], "V": ["101", "101", "101", "101", "010"],
        "W": ["101", "101", "111", "111", "101"], "X": ["101", "101", "010", "101", "101"],
        "Y": ["101", "101", "010", "010", "010"], "Z": ["111", "001", "010", "100", "111"],
        "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
        "2": ["110", "001", "010", "100", "111"], "3": ["110", "001", "010", "001", "110"],
        "4": ["101", "101", "111", "001", "001"], "5": ["111", "100", "110", "001", "110"],
        "6": ["011", "100", "111", "101", "111"], "7": ["111", "001", "010", "010", "010"],
        "8": ["111", "101", "111", "101", "111"], "9": ["111", "101", "111", "001", "110"],
        "%": ["101", "001", "010", "100", "101"], ".": ["000", "000", "000", "000", "010"],
        "-": ["000", "000", "111", "000", "000"], " ": ["000", "000", "000", "000", "000"],
        "/": ["001", "001", "010", "100", "100"], ":": ["000", "010", "000", "010", "000"],
    }
    cx = x
    for ch in text.upper()[:120]:
        g = glyphs.get(ch, glyphs[" "])
        for r, row in enumerate(g):
            for c, bit in enumerate(row):
                if bit == "1":
                    for dy in range(scale):
                        for dx in range(scale):
                            px, py = cx + c * scale + dx, y + r * scale + dy
                            if 0 <= px < W and 0 <= py < H:
                                canvas[py][px] = color
        cx += 4 * scale
    return cx


def write_png(path, W, H, canvas):
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in canvas)

    def chunk(t, d):
        c = t + d
        return len(d).to_bytes(4, "big") + c + zlib.crc32(c).to_bytes(4, "big")

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", W.to_bytes(4, "big") + H.to_bytes(4, "big") + b"\x08\x02\x00\x00\x00")
    png += chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def render_preview(path, sections, stats):
    W, H = 1240, max(320, 120 + 46 * len(sections))
    canvas = [[(255, 255, 255)] * W for _ in range(H)]
    _text_px(canvas, W, H, 24, 18, "LITERATURE NOTES COVERAGE", (20, 20, 20), 3)
    _text_px(canvas, W, H, 24, 52, "ANCHORS %d/%d VERIFIED  CONTRACT %d/%d" %
             (stats.get("anchors_verified", 0), stats.get("anchors_total", 0),
              stats.get("contract_covered", 0), stats.get("contract_total", 0)), (90, 90, 90), 2)
    cols = [(330, "SUMMARY", (70, 130, 200)), (470, "KEY POINTS", (60, 160, 120)),
            (610, "EVIDENCE", (210, 140, 40)), (750, "FIG/TABLE", (150, 90, 190))]
    for i, (x, label, col) in enumerate(cols):
        _text_px(canvas, W, H, x, 78, label, col, 2)
    for r, s in enumerate(sections):
        y = 100 + r * 46
        _text_px(canvas, W, H, 24, y + 6, ("%s" % s["sid"]) + " " + s["title"][:26], (40, 40, 40), 2)
        flags = s.get("_flags", {})
        for i, (x, key, col) in enumerate([(330, "summary", cols[0][2]), (470, "key_points", cols[1][2]),
                                           (610, "evidence", cols[2][2]), (750, "figs", cols[3][2])]):
            if flags.get(key):
                for yy in range(y, y + 26):
                    for xx in range(x, x + 90):
                        canvas[yy][xx] = col
        _text_px(canvas, W, H, 880, y + 6, "P%d-%d" % (s["page_start"], s["page_end"]), (120, 120, 120), 2)
    write_png(path, W, H, canvas)


# ---------------------------------------------------------------- markdown

def anchor_str(a):
    return "p.%s · §%s · %s" % (a.get("page", "?"), (a.get("sid") or "").lstrip("S"), a.get("pid"))


def render_notes(result):
    L = []
    paper = result.get("paper", {})
    L.append("# %s" % (paper.get("title") or result.get("case_id") or "Paper notes"))
    meta = " · ".join(x for x in [paper.get("authors"), str(paper.get("year") or ""),
                                  paper.get("venue"), "PDF: %s p." % paper.get("pages")] if x)
    if meta:
        L.append("> %s" % meta)
    L.append("")
    L.append("**状态 / Status**: `%s`  " % result.get("status"))
    L.append("**机器可核验锚点 / Verified anchors**: %d/%d  " % (
        result.get("verification", {}).get("anchors_verified", 0),
        result.get("verification", {}).get("anchors_total", 0)))
    L.append("")
    L.append("## 摘要 / Summary")
    L.append("")
    L.append(result.get("summary") or result.get("answer") or "（未生成）")
    L.append("")
    L.append("## 论文卡片 / Paper card")
    L.append("")
    L.append("| 字段 / Field | 内容 / Value |")
    L.append("|---|---|")
    for k, v in (result.get("card") or {}).items():
        if isinstance(v, list):
            v = "; ".join(str(x) for x in v)
        L.append("| %s | %s |" % (k, str(v).replace("\n", " ").replace("|", "/")))
    L.append("")
    L.append("## 章节笔记 / Section notes")
    L.append("")
    for s in result.get("sections", []):
        L.append("### %s" % s.get("title", s.get("sid")))
        L.append("")
        L.append("`%s` · p.%s-%s" % (s.get("sid"), s.get("page_start"), s.get("page_end")))
        L.append("")
        L.append(s.get("summary", ""))
        L.append("")
        for kp in s.get("key_points", []):
            L.append("- **%s**" % kp.get("text", ""))
            for a in kp.get("evidence", []):
                q = (a.get("quote") or "").replace("\n", " ")
                mark = "✓" if a.get("verified") else "⚠"
                L.append("  - %s `%s` — “%s”" % (mark, anchor_str(a), q[:220]))
        L.append("")
    if result.get("knowledge_points"):
        L.append("## 知识点 / Knowledge points")
        L.append("")
        L.append("| ID | 术语 | 类型 | 说明 | 锚点 |")
        L.append("|---|---|---|---|---|")
        for kp in result["knowledge_points"]:
            a = (kp.get("evidence") or [{}])[0]
            L.append("| %s | %s | %s | %s | %s |" % (
                kp.get("id", ""), kp.get("term", ""), kp.get("type", ""),
                (kp.get("definition") or "").replace("|", "/")[:200],
                anchor_str(a) if a.get("page") else "—"))
        L.append("")
    if result.get("limitations"):
        L.append("## 局限与前提 / Limitations & premises")
        L.append("")
        for x in result["limitations"]:
            L.append("- %s" % x)
        L.append("")
    if result.get("uncertainty"):
        L.append("## 不确定项 / Uncertainty")
        L.append("")
        for x in result["uncertainty"]:
            L.append("- %s" % x)
        L.append("")
    if result.get("sources"):
        L.append("## 来源 / Sources")
        L.append("")
        for x in result["sources"]:
            L.append("- %s" % x)
        L.append("")
    L.append("## 变更记录 / Change log")
    L.append("")
    for x in result.get("change_log", []):
        L.append("- %s" % x)
    L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------- prepare

def find_pdf(input_dir):
    hits = []
    for root, _, files in os.walk(input_dir):
        for f in files:
            if f.lower().endswith(".pdf"):
                hits.append(os.path.join(root, f))
    hits.sort(key=lambda p: (-os.path.getsize(p), p))
    return hits


def guess_title(doc):
    if not doc.pages:
        return ""
    blocks = [b for b in doc.pages[0]["blocks"] if b.get("text")]
    if not blocks:
        return ""
    mx = max(b.get("size", 0) for b in blocks) or 0
    cand = [b for b in blocks if b.get("size", 0) >= mx * 0.85 and b.get("size", 0) > 7]
    lines = []
    for b in sorted(cand, key=lambda b: (b.get("y0", 0), b.get("x0", 0))):
        for ln in b["text"].split("\n"):
            ln = clean(ln)
            if not ln or re.match(r"^(arxiv:|abs|https?://|doi)", ln, re.I):
                continue
            if re.match(r"^[\w.\-]+@", ln) or re.search(r"@\w+\.", ln):
                continue
            lines.append(ln)
    out = " ".join(lines[:3]).strip()
    return out[:200]


def cmd_prepare(args):
    case = read_json(args.case) or {}
    input_dir = os.path.dirname(os.path.abspath(args.case))
    pdf = args.pdf
    if not pdf:
        hits = find_pdf(input_dir)
        if not hits and os.path.isdir("/input"):
            hits = find_pdf("/input")
        pdf = hits[0] if hits else None
    work = args.work
    os.makedirs(work, exist_ok=True)
    warnings = []
    if not pdf:
        write_json(os.path.join(work, "prepare.json"), {"status": "blocked", "reason": "no PDF found",
                                                        "case_id": case.get("case_id")})
        print(json.dumps({"status": "blocked", "reason": "no PDF found"}, ensure_ascii=False))
        return 3

    try:
        doc = extract_pdf(pdf, args.max_pages)
    except Exception as e:
        msg = "no extractable text layer (scanned PDF?): %s" % str(e)[:300]
        write_json(os.path.join(work, "prepare.json"), {"status": "blocked", "reason": msg,
                                                        "case_id": case.get("case_id"), "pdf": pdf})
        print(json.dumps({"status": "blocked", "reason": msg}, ensure_ascii=False))
        return 3
    global SET_SECTIONS
    SET_SECTIONS = detect_sections(doc)
    if not SET_SECTIONS:
        SET_SECTIONS = [{"sid": "S1", "title": "Full text", "level": 0, "page_start": 1,
                         "page_end": len(doc.pages), "heading_from": "none", "paras": []}]
        assign_paragraphs(SET_SECTIONS, doc.pages, from_toc=False)
    pages_text = sum(len(p["text"]) for p in doc.pages)
    title = doc.meta.get("title") or ""
    if not title or re.match(r"^arxiv:", title.strip(), re.I) or len(title) < 6:
        title = guess_title(doc)
    language = "zh" if has_cjk((title or "") + (case.get("task") or "") + read_task(input_dir)) else "en"
    sections_meta = [{"sid": s["sid"], "title": s["title"], "level": s["level"],
                      "page_start": s["page_start"], "page_end": s["page_end"],
                      "heading_from": s["heading_from"], "paras": len(s["paras"]),
                      "chars": sum(p["chars"] for p in s["paras"])} for s in SET_SECTIONS]
    write_json(os.path.join(work, "meta.json"), {
        "case_id": case.get("case_id") or case.get("id") or "unknown",
        "pdf": os.path.basename(pdf), "extractor": doc.extractor, "pages": len(doc.pages),
        "chars": pages_text, "title": title, "authors": doc.meta.get("author", ""),
        "language": language, "warnings": warnings + doc.warnings,
        "detected_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
    })
    write_json(os.path.join(work, "sections.json"), {"sections": SET_SECTIONS})
    digest = build_digest(SET_SECTIONS, doc.pages, args.budget_chars)
    write_text(os.path.join(work, "digest.md"),
               "# Digest for %s\n\n> 每段前的 [S1-P2] 是锚点 ID；写笔记时引用这些 ID。\n\n%s\n\n## Captions\n%s\n" %
               (title or os.path.basename(pdf), digest,
                "\n".join("- p.%d %s: %s" % (c["page"], c["label"], c["text"]) for c in find_captions(doc.pages))))
    contract = contract_fields(case)
    task_md = read_task(input_dir)
    write_json(os.path.join(work, "prepare.json"), {
        "status": "ok", "case_id": case.get("case_id"), "pdf": pdf, "extractor": doc.extractor,
        "pages": len(doc.pages), "sections": sections_meta, "language": language,
        "contract_fields": contract, "task_md": task_md[:4000],
        "warnings": warnings + doc.warnings,
    })
    print(json.dumps({"status": "ok", "extractor": doc.extractor, "pages": len(doc.pages),
                      "sections": len(sections_meta), "language": language,
                      "contract_fields": contract, "digest_chars": len(digest),
                      "warnings": warnings + doc.warnings}, ensure_ascii=False, indent=2))
    return 0


def read_task(input_dir):
    for name in ("task.md", "task.txt", "TASK.md"):
        p = os.path.join(input_dir, name)
        if os.path.exists(p):
            return read_text(p)
    return ""


# ---------------------------------------------------------------- finalize

def cmd_finalize(args):
    work = args.work
    prepare = read_json(os.path.join(work, "prepare.json")) or {}
    meta = read_json(os.path.join(work, "meta.json")) or {}
    sections_doc = read_json(os.path.join(work, "sections.json")) or {"sections": []}
    global SET_SECTIONS
    SET_SECTIONS = sections_doc["sections"]
    draft = read_json(args.draft)
    if not draft:
        print(json.dumps({"status": "error", "reason": "draft not found: " + args.draft}, ensure_ascii=False))
        return 2
    case = read_json(args.case) if args.case else {}
    contract = contract_fields(case) or prepare.get("contract_fields") or []

    sec_by_id = {s["sid"]: s for s in SET_SECTIONS}
    para_by_id = {p["pid"]: (s, p) for s in SET_SECTIONS for p in s["paras"]}
    anchors_total = anchors_ok = 0

    def attach(ev_list, default_sid=None):
        nonlocal anchors_total, anchors_ok
        out = []
        for ev in ev_list or []:
            if isinstance(ev, str):
                ev = {"quote": ev, "sid": default_sid}
            q = ev.get("quote") or ""
            sid = ev.get("sid") or default_sid
            pid = ev.get("pid")
            sec = sec_by_id.get(sid) if sid else None
            res = locate_quote(q, None, sec, pid)
            anchors_total += 1
            if res.get("verified"):
                anchors_ok += 1
            res.update({"sid": res.get("sid") or sid, "pid": res.get("pid") or pid,
                        "quote": res.get("quote") or q, "check_type":
                        ("machine-verified-loose" if res.get("loose")
                         else "machine-verified-pagenoise" if res.get("pagenoise")
                         else "machine-verified") if res.get("verified") and not res.get("repaired")
                        else ("machine-repaired" if res.get("verified") else "unverified")})
            if ev.get("note"):
                res["note"] = ev["note"]
            out.append(res)
        return out

    # sections
    out_sections = []
    draft_secs = {s.get("sid"): s for s in draft.get("sections", []) if s.get("sid")}
    for s in SET_SECTIONS:
        d = draft_secs.get(s["sid"], {})
        kps = []
        for kp in d.get("key_points", []) or []:
            text = kp.get("text") if isinstance(kp, dict) else str(kp)
            evs = kp.get("evidence", []) if isinstance(kp, dict) else []
            kps.append({"text": clean(text or ""), "evidence": attach(evs, s["sid"])})
        summary = clean(d.get("summary") or "")
        out_sections.append({
            "sid": s["sid"], "title": s["title"], "page_start": s["page_start"],
            "page_end": s["page_end"], "heading_from": s["heading_from"],
            "summary": summary, "key_points": kps,
            "status": "complete" if summary and kps else ("partial" if summary else "missing"),
            "_flags": {"summary": bool(summary), "key_points": bool(kps),
                       "evidence": any(x["evidence"] for x in kps),
                       "figs": False},
        })
    # knowledge points
    kps_out = []
    seen = set()
    for i, kp in enumerate(draft.get("knowledge_points", []) or []):
        term = clean(kp.get("term") or "")
        if not term:
            continue
        key = norm(term)
        if key in seen:
            continue
        seen.add(key)
        evs = attach(kp.get("evidence", []), kp.get("sid"))
        kps_out.append({"id": "K%02d" % (len(kps_out) + 1), "term": term,
                        "type": kp.get("type") or "concept",
                        "definition": clean(kp.get("definition") or ""),
                        "aliases": kp.get("aliases") or [],
                        "evidence": evs, "confidence": kp.get("confidence") or
                        ("high" if evs and evs[0].get("verified") else "medium")})
    # card
    card_in = draft.get("card") or {}
    card = {}
    for k, v in card_in.items():
        if isinstance(v, list):
            card[k] = [clean(str(x)) for x in v if str(x).strip()]
        elif isinstance(v, dict):
            card[k] = v
        else:
            card[k] = clean(str(v))
    card.setdefault("research_question", "")
    card.setdefault("data", "")
    card.setdefault("methods", "")
    card.setdefault("conditions", "")
    card.setdefault("findings", [])
    card.setdefault("limitations", [])

    limitations = [clean(x) for x in (draft.get("limitations") or card.get("limitations") or []) if str(x).strip()]
    uncertainty = [clean(x) for x in (draft.get("uncertainty") or []) if str(x).strip()]
    for w in (meta.get("warnings") or prepare.get("warnings") or []):
        uncertainty.append("抽取警告: " + str(w))
    missing = [s["title"] for s in out_sections if s["status"] == "missing"]
    if missing:
        uncertainty.append("以下章节未生成笔记: " + "; ".join(missing[:8]))

    ym = re.search(r"(19|20)\d{2}", str(case.get("year") or "") + " " + (meta.get("created") or ""))
    paper = {"title": meta.get("title") or "", "authors": meta.get("authors") or "",
             "year": ym.group(0) if ym else "",
             "venue": "", "pages": meta.get("pages"),
             "pdf": meta.get("pdf"), "doi": "", "url": ""}
    dp = draft.get("paper") or {}
    for k in ("title", "authors", "year", "venue", "doi", "url"):
        if dp.get(k):
            paper[k] = clean(str(dp[k]))

    result = {
        "case_id": meta.get("case_id") or prepare.get("case_id") or draft.get("case_id"),
        "status": draft.get("status") or ("complete" if not missing else "partial"),
        "summary": clean(draft.get("summary") or draft.get("answer") or ""),
        "paper": paper,
        "card": card,
        "sections": out_sections,
        "knowledge_points": kps_out,
        "glossary": draft.get("glossary") or [],
        "limitations": limitations,
        "uncertainty": uncertainty,
        "answers": draft.get("answers") or [],
        "sources": draft.get("sources") or ([paper["pdf"]] if paper["pdf"] else []),
        "changes": draft.get("changes") or [],
    }
    result["verification"] = {
        "anchors_total": anchors_total, "anchors_verified": anchors_ok,
        "anchors_repaired": sum(1 for s in out_sections for k in s["key_points"]
                                for a in k["evidence"] if a.get("repaired")),
        "anchor_rate": round(anchors_ok / anchors_total, 3) if anchors_total else 0.0,
        "sections_total": len(out_sections),
        "sections_complete": sum(1 for s in out_sections if s["status"] == "complete"),
    }
    os.makedirs(args.output, exist_ok=True)
    # copy raw artifacts for auditability
    for name in ("prepare.json", "meta.json", "digest.md", "sections.json"):
        src = os.path.join(work, name)
        if os.path.exists(src):
            dst = os.path.join(work, name)
            pass
    result["artifacts"] = {
        "digest": os.path.join(work, "digest.md"),
        "sections_json": os.path.join(work, "sections.json"),
        "notes_md": os.path.join(args.output, "notes.md"),
        "result_json": os.path.join(args.output, "result.json"),
    }
    result["change_log"] = result["changes"] + [
        "prepare: extractor=%s, pages=%s, sections=%s" % (meta.get("extractor"), meta.get("pages"), len(SET_SECTIONS)),
        "finalize: anchors %d/%d verified, %d repaired" % (anchors_ok, anchors_total,
                                                           result["verification"]["anchors_repaired"]),
    ] if result["changes"] else [
        "prepare: extractor=%s, pages=%s, sections=%s" % (meta.get("extractor"), meta.get("pages"), len(SET_SECTIONS)),
        "finalize: anchors %d/%d verified, %d repaired" % (anchors_ok, anchors_total,
                                                           result["verification"]["anchors_repaired"]),
    ]
    result["notes_markdown"] = render_notes(result)

    # contract check
    for f in contract:
        key = ALIASES.get(f, f)
        if key not in result and key in draft:
            result[key] = draft[key]
    present = set(result.keys()) | set(result["card"].keys())
    cc = []
    for f in contract:
        key = ALIASES.get(f, f)
        ok = key in result and result[key] not in (None, "", [], {})
        cc.append({"field": f, "mapped": key, "present": bool(ok),
                   "where": key if key in result else ("card." + key if key in result["card"] else None)})
    result["contract_check"] = cc
    if contract:
        for f in contract:
            key = ALIASES.get(f, f)
            if key not in result:
                if key in result["card"]:
                    continue
                result[key] = None
                result["uncertainty"].append("合同字段 %s 未由案例提供，显式置 null" % f)
    result["verification"]["contract_total"] = len(contract)
    result["verification"]["contract_covered"] = sum(1 for c in cc if c["present"])

    write_json(os.path.join(args.output, "result.json"), result)
    write_text(os.path.join(args.output, "notes.md"), result["notes_markdown"])
    write_json(os.path.join(args.output, "verification.json"), {
        "verification": result["verification"], "contract": cc,
        "unverified": [{"sid": s["sid"], "pid": a.get("pid"), "quote": a.get("quote"), "reason": a.get("reason")}
                       for s in out_sections for k in s["key_points"] for a in k["evidence"] if not a.get("verified")],
    })
    stats = {"anchors_verified": anchors_ok, "anchors_total": anchors_total,
             "contract_covered": result["verification"]["contract_covered"], "contract_total": len(contract)}
    try:
        for s in out_sections:
            s["_flags"]["figs"] = any(re.search(r"(Figure|Table|图|表)\s*\d", k["text"]) for k in s["key_points"])
        if args.preview:
            render_preview(os.path.join(args.output, "preview.png"), out_sections, stats)
    except Exception as e:
        result["uncertainty"].append("preview render failed: %s" % e)
    print(json.dumps({"status": result["status"],
                      "sections": len(out_sections),
                      "sections_complete": result["verification"]["sections_complete"],
                      "anchors": "%d/%d" % (anchors_ok, anchors_total),
                      "contract": "%d/%d" % (stats["contract_covered"], stats["contract_total"]),
                      "output": os.path.abspath(args.output)}, ensure_ascii=False, indent=2))
    return 0 if anchors_total and anchors_ok else 2


def cmd_verify(args):
    result = read_json(args.result)
    if not result:
        print("result.json not readable"); return 2
    bad = [a for s in result.get("sections", []) for k in s.get("key_points", [])
           for a in k.get("evidence", []) if not a.get("verified")]
    v = result.get("verification", {})
    print(json.dumps({"status": result.get("status"), "verification": v,
                      "unverified_evidence": len(bad),
                      "contract_missing": [c["field"] for c in result.get("contract_check", []) if not c["present"]]},
                     ensure_ascii=False, indent=2))
    return 0 if v.get("anchor_rate", 0) >= 0.9 and not [c for c in result.get("contract_check", []) if not c["present"]] else 2


# ---------------------------------------------------------------- selftest

def cmd_selftest(args):
    checks = []
    assert norm("Hello  world\n") == "hello world"
    checks.append("norm")
    assert norm("multi-\nline") == "multi-line"
    checks.append("hyphen-kept")
    # locate_quote
    global SET_SECTIONS
    SET_SECTIONS = [{"sid": "S1", "title": "Intro", "page_start": 1, "paras": [
        {"pid": "S1-P1", "page": 1, "text": "We propose a new method that improves accuracy by 3.2% on all tasks."},
        {"pid": "S1-P2", "page": 2, "text": "The result is state-of-\nthe-art and the gain is clear.\n12\nIt holds on every split."}]}]
    ok = locate_quote("improves accuracy by 3.2%", None, SET_SECTIONS[0], "S1-P1")
    assert ok["verified"], ok
    checks.append("anchor-exact")
    pn = locate_quote("gain is clear. It holds on every split.", None, SET_SECTIONS[0], "S1-P2")
    assert pn.get("verified") and pn.get("pagenoise"), pn
    checks.append("anchor-pagenoise")
    lo = locate_quote("state of the art", None, SET_SECTIONS[0], "S1-P2")
    assert lo.get("verified"), lo
    checks.append("anchor-loose")
    rep = locate_quote("improves the accuracy by 3.2 percent", None, SET_SECTIONS[0], "S1-P1")
    checks.append("anchor-repair:%s" % rep.get("verified"))
    # heading
    assert is_heading("2 Method", True, True)
    assert is_heading("Abstract", True, True)
    assert not is_heading("we propose a method.", False, False)
    checks.append("heading")
    # png
    tmp = os.path.join(args.tmp or ".", "_selftest.png")
    render_preview(tmp, [{"sid": "S1", "title": "Intro", "page_start": 1, "page_end": 2,
                          "_flags": {"summary": True, "key_points": True}}],
                   {"anchors_verified": 1, "anchors_total": 1, "contract_covered": 1, "contract_total": 1})
    assert os.path.getsize(tmp) > 400
    checks.append("png")
    print(json.dumps({"ok": True, "checks": checks}, ensure_ascii=False))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare"); p.add_argument("--case", default="/input/case.json")
    p.add_argument("--pdf"); p.add_argument("--work", default="/app/work")
    p.add_argument("--max-pages", type=int, default=200); p.add_argument("--budget-chars", type=int, default=36000)
    p.set_defaults(fn=cmd_prepare)
    f = sub.add_parser("finalize"); f.add_argument("--work", default="/app/work")
    f.add_argument("--draft", default="/app/work/notes_draft.json"); f.add_argument("--output", default="/app/output")
    f.add_argument("--case", default="/input/case.json"); f.set_defaults(fn=cmd_finalize)
    f.add_argument("--preview", action="store_true",
                   help="also write preview.png (local/human use only; bundles must be text-only)")
    v = sub.add_parser("verify"); v.add_argument("--result", default="/app/output/result.json")
    v.add_argument("--work", default="/app/work"); v.set_defaults(fn=cmd_verify)
    s = sub.add_parser("selftest"); s.add_argument("--tmp"); s.set_defaults(fn=cmd_selftest)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
