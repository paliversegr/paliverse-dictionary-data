#!/usr/bin/env python3
"""Build one PaliVerse Dictionary data file from the DPD database and CST source texts.

Usage: build_data.py DPD_DB OUT_JSON CST_XML [CST_XML ...]

Output: {"v": DPD release, "forms": {form: [headword ids, grammar, deconstructor]}, "hw": {id: entry}}
Data: Digital Pāḷi Dictionary by Bodhirasa Bhikkhu, CC BY-NC-SA 4.0 (https://www.dpdict.net/).
"""
import json
import re
import sqlite3
import sys

L = "a-zāīūṅñṭḍṇḷṃ"
SH = {"ā": "a", "ī": "i", "ū": "u"}
TOKEN = re.compile(rf"[{L}]+(?:'[{L}]+)*")


def text(xml):
    xml = re.sub(r"<note>.*?</note>", "", xml, flags=re.S)
    return re.sub(r"<[^>]+>", " ", xml)


def text_joined(xml):
    """The same with the words whole that the edition prints partly in bold: <hi rend="bold">pītī</hi>ti is pītīti."""
    xml = re.sub(r"<note>.*?</note>", "", xml, flags=re.S)
    return re.sub(r"<[^>]+>", " ", re.sub(r"</?hi\b[^>]*>", "", xml))


def norm(s):
    s = s.lower().replace("ṁ", "ṃ").replace("’", "'").replace("‘", "'")
    return re.sub(r"'+", "'", s)


def cand(t):
    """Spellings to try for a token; tokens with an apostrophe (e.g. dhamma'nti) are joined words."""
    if "'" not in t:
        return [t]
    h = t.split("'")[0]
    out = [t.replace("'", ""), h]
    if h[-1:] in SH:
        out.append(h[:-1] + SH[h[-1]])
    out.append(h + "ṃ")
    return out


def cand_audit(t):
    """For a word that DPD does not have as written: the spellings the audit tool tries. Before a quotation mark with ti the
    last vowel is long, or a final ṃ is lost with the n of nti; and ti can be joined to ādi or pi."""
    def ends(w):
        return [w, w + "ṃ"] + ([w[:-1] + SH[w[-1]]] if w[-1:] in SH else [])
    out = ends(t)
    m = re.match(r"(.*?)(n?)ti(ād[iī].*|pi)?$", t)
    if m:
        out += (ends(m.group(1)) if m.group(1) else []) + ([m.group(3)] if m.group(3) else [])
    return out


def loads(s):
    return json.loads(s) if s else []


def main(db_path, out_path, xml_paths, audit=False):
    """audit=True is for build_audit_data.py: it adds the words printed partly in bold, and the parts of every
    deconstruction instead of the first one only."""
    con = sqlite3.connect(db_path)
    version = con.execute("select value from db_info where key='dpd_release_version'").fetchone()[0]

    tokens = set()
    total = 0
    for p in xml_paths:
        xml = open(p, encoding="utf-16").read()
        toks = TOKEN.findall(norm(text(xml)))
        total += len(toks)
        tokens.update(toks)
        if audit:
            tokens.update(TOKEN.findall(norm(text_joined(xml))))
            tokens.update(p for t in list(tokens) if "'" in t for p in t.split("'"))

    def lookup(key):
        r = con.execute("select headwords, grammar, deconstructor from lookup where lookup_key=?", (key,)).fetchone()
        if not r:
            return None
        e = [loads(r[0]), loads(r[1]), loads(r[2])]
        return e if (e[0] or e[2]) else None

    forms = {}
    for t in sorted(tokens):
        for c in cand(t):
            if c in forms:
                continue
            e = lookup(c)
            if e:
                forms[c] = e
        if audit and t not in forms:
            for c in cand_audit(t):
                e = None if c in forms else lookup(c)
                if e:
                    forms[c] = e
    # parts of the first deconstruction, so the card can show each part with its meaning (for an audit, of every one)
    for key in list(forms):
        for dec in forms[key][2] if audit else forms[key][2][:1]:
            for part in (x.strip() for x in dec.split("+")):
                if part and part not in forms:
                    e = lookup(part)
                    if e:
                        forms[part] = e

    ids = sorted({i for e in forms.values() for i in e[0]})
    hw = {}
    fields = (("l", "lemma_1"), ("p", "pos"), ("m", "meaning_1"), ("g", "grammar"), ("lit", "meaning_lit"),
              ("c", "construction"), ("r", "root_key"), ("ct", "compound_type"), ("n", "ebt_count"), ("pc", "plus_case"))
    cols = ", ".join(f for _, f in fields) + ", meaning_2"
    for i in ids:
        r = con.execute(f"select {cols} from dpd_headwords where id=?", (i,)).fetchone()
        if not r:
            continue
        d = {}
        for (k, _), v in zip(fields, r):
            if k == "m" and not v:
                v = r[-1]  # entries without a finished meaning use DPD's second meaning field
            if isinstance(v, str):
                v = re.sub(r"<[^>]+>", "", v)  # DPD marks sound changes with <b>…</b>
            if v not in ("", None, 0):
                d[k] = v
        hw[str(i)] = d

    found = sum(1 for t in tokens if any(c in forms for c in cand(t)))
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"v": version, "forms": dict(sorted(forms.items())), "hw": hw}, f, ensure_ascii=False, separators=(",", ":"))
    return {"version": version, "words": total, "distinct": len(tokens), "distinct_found": found,
            "forms": len(forms), "headwords": len(hw)}


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    print(json.dumps(main(sys.argv[1], sys.argv[2], sys.argv[3:]), ensure_ascii=False))
