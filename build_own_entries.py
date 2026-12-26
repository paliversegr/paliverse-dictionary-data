#!/usr/bin/env python3
"""The Venerable's entries that have no DPD headword in the texts: phrases and compounds, found directly in the Pāli.

    python3 build_own_entries.py <folder with dn.json ...> <dpd.db> <cst/romn> <output folder>

own-entries.csv: pali, english, greek, type (word / phrase), root, commentary (number of places), forms (as written in
the texts, separated by " | "). A program finds the entry by its forms: the longest form first.
lookup.json: the same and the preferred terms, for the audit tool: every row of the glossary, and for each DPD
headword ("lemma"), word form and phrase as written in the texts ("forms") the numbers of its rows, counted from 0.
not-found.csv: entries found nowhere, with DPD's or the text's nearest spelling where there is one.
Words are found by the stem and the usual endings, phrases word by word in any inflected form (DPD). The forms are
made by a program and were not read one by one. Needs openpyxl.
"""
import collections as C, contextlib, csv, glob, io, json, os, re, sqlite3, sys
import build_data as bd
import build_preferred_terms as b

END = (r"(?:[aāiīuūoe]|aṃ|iṃ|uṃ|ena|āya|assa|ssa|smiṃ|mhi|amhi|asmiṃ|asmā|esu|āsu|īsu|ūsu|ehi|āhi|īhi|ūhi|ānaṃ|īnaṃ|ūnaṃ|āni|ino|inaṃ|inā"
       r"|āyo|iyo|iyā|iyaṃ|uno|unā|avo)")


def main(src, db, cst, out):
    with contextlib.redirect_stdout(io.StringIO()):
        pref, miss, gl = b.main(src, os.devnull)
    con = sqlite3.connect(db)
    id2l = {i: b.lemma(l) for i, l in con.execute('select id, lemma_1 from dpd_headwords')}
    full = set(id2l.values())
    near = C.defaultdict(set)
    for l in full:
        near[b.fold(l)].add(l)
    seqs, cnt = [], {'mul': C.Counter(), 'att': C.Counter()}
    for p in sorted(glob.glob(os.path.join(cst, '*.xml'))):
        k = re.search(r'\.(mul|att)\.', p)
        if k:
            for para in re.findall(r'<p\b[^>]*>(.*?)</p>', open(p, encoding='utf-16').read(), flags=re.S):
                s = bd.TOKEN.findall(bd.norm(bd.text(para)))
                seqs.append((k.group(1), s))
                cnt[k.group(1)].update(s)
    lk, idx, forms, stems = {}, C.defaultdict(list), C.defaultdict(set), C.defaultdict(list)

    def lems(w):
        if w not in lk:
            lk[w] = set()
            for c in bd.cand(w):
                r = con.execute('select headwords from lookup where lookup_key=?', (c,)).fetchone()
                if r and r[0]:
                    lk[w] = {id2l[i] for i in json.loads(r[0]) if i in id2l}
                    break
        return lk[w]
    for i, (_, s) in enumerate(seqs):
        for j, w in enumerate(s):
            idx[w].append((i, j))
    for w in idx:
        stems[w[:4]].append(w)
        for l in lems(w):
            forms[l].add(w)
    fidx = C.defaultdict(set)
    for w in idx:
        fidx[b.fold(w)].add(w)
    found, none = [], []
    for m in sorted(miss):
        en = '; '.join(C.OrderedDict.fromkeys(x[0] for x in gl[m] if x[0]))
        el = '; '.join(C.OrderedDict.fromkeys(x[1] for x in gl[m] if x[1]))
        ws = [x for x in (re.sub(r"[^\w]", '', w) for w in m.split()) if x]
        hits = {'mul': C.Counter(), 'att': C.Counter()}
        if len(ws) == 1:
            m1 = ws[0]
            fs = set(forms.get(m1, ()))
            if not fs and len(lems(m1)) == 1:
                fs = set(forms[next(iter(lems(m1)))])
            rx = re.compile('^' + re.escape(re.sub(r'(?:[aāiīuū]ṃ?|[oe])$', '', m1)) + END + '$')
            fs |= {w for w in stems[m1[:4]] if w == m1 or rx.match(w)}
            for f in fs:
                for k in hits:
                    if cnt[k][f]:
                        hits[k][f] = cnt[k][f]
        elif ws:
            S = []
            for w in ws:
                q = {w}
                for l in lems(w) | ({w} if w in full else set()):
                    q |= forms.get(l, set())
                S.append(q)
            a = min(range(len(S)), key=lambda i: sum(len(idx.get(x, ())) for x in S[i]))
            for x in S[a]:
                for i, j in idx.get(x, ()):
                    k, s = seqs[i]
                    o = j - a
                    if o >= 0 and o + len(S) <= len(s) and all(s[o + t] in S[t] for t in range(len(S))):
                        hits[k][' '.join(s[o:o + len(S)])] += 1
        r, c = sum(hits['mul'].values()), sum(hits['att'].values())
        if r + c:
            fs = [f for f, _ in sorted((hits['mul'] + hits['att']).items(), key=lambda q: (-q[1], q[0]))]
            found.append([m, en, el, 'phrase' if len(ws) > 1 else 'word', r, c, ' | '.join(fs)])
        else:
            sug = []
            for w in ws:
                n = [x for x in near[b.fold(w)] | fidx[b.fold(w)] if x != w]
                if n and w not in idx:
                    sug.append(w + ' → ' + ' / '.join(sorted(n)[:3]))
            part = '' if len(ws) != 1 or len(ws[0]) < 7 else next((w for w in sorted(idx) if ws[0][:-1] in w), '')
            none.append([m, en, el, '; '.join(sug), part])
    for name, headr, rows in (('own-entries.csv', ['pali', 'english', 'greek', 'type', 'root', 'commentary', 'forms'], found),
                              ('not-found.csv', ['pali', 'english', 'greek', 'nearest spelling', 'found only inside'], none)):
        with open(os.path.join(out, name), 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(headr)
            w.writerows(rows)
    import hashlib
    import openpyxl
    xlsx = sorted(glob.glob(os.path.join(b.HERE, 'glossary', 'Venerable*.xlsx')))[-1]
    rows = [[str(r[2]), str(r[3]), str(r[4] or '')] for r in openpyxl.load_workbook(xlsx, read_only=True).active.iter_rows(min_row=2, values_only=True)
            if r[2] and str(r[2]).strip() and r[3] and str(r[3]).strip()]
    fm = {}
    for m, _, _, _, _, _, fs in found:
        for f in fs.split(' | '):
            fm[f] = sorted(set(fm.get(f, [])) | {x[2] for x in gl[m]})
    json.dump({'v': 1, 'source': os.path.basename(xlsx), 'source_sha256': hashlib.sha256(open(xlsx, 'rb').read()).hexdigest(), 'rows': rows,
               'lemma': {l: sorted({x[2] for x in v}) for l, v in pref.items()}, 'forms': fm},
              open(os.path.join(out, 'lookup.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print(len(miss), 'entries without a DPD headword in the texts:', len(found), 'found,', len(none), 'not found')
    print(C.Counter((x[3], 'root' if x[4] else 'commentary only') for x in found))
    return found, none


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
