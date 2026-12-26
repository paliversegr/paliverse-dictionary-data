#!/usr/bin/env python3
"""The Venerable's entries that have no DPD headword in the texts: phrases and compounds, found directly in the Pāli.

    python3 build_own_entries.py <folder with dn.json ...> <dpd.db> <cst/romn> <output folder>

own-entries.csv: pali, english, greek, type (word / phrase), root, commentary, later (number of places;
later: sub-commentaries, manuals and other works), spelling (of the texts, where it differs from the glossary), forms (as written in
the texts, separated by " | "). A program finds the entry by its forms: the longest form first.
lookup.json: the same and the preferred terms, for the audit tool: every row of the glossary, and for each DPD
headword ("lemma"), word form and phrase as written in the texts ("forms") the numbers of its rows, counted from 0.
phrases.csv and PHRASES.md: every phrase of the glossary, and every word that has its own rendering in one context, with the
Venerable's rendering, where it stands and in which forms. PHRASES.md is for reading.
not-found.csv: entries found nowhere in the texts and not in DPD, with DPD's or the text's nearest spelling where there is one.
Words are found by the stem and the usual endings, phrases word by word in any inflected form (DPD). The forms are
made by a program and were not read one by one. Needs openpyxl.
"""
import collections as C, contextlib, csv, glob, io, json, os, re, sqlite3, sys
import build_data as bd
import build_preferred_terms as b

# The spelling of the texts for entries that are found in none of them as they are written in the glossary. Each was checked
# against DPD's meaning and the texts (26 Dec 2026). The glossary is not changed: only the search uses these.
NEAR = {
    'abhisamācārikasīla': 'ābhisamācārikasīla', 'adhisallekhata': 'adhisallekhati', 'ahetukappaṭisandhi': 'ahetukapaṭisandhi',
    'akuppācetovimutti': 'akuppā cetovimutti', 'amateyya': 'amatteyya', 'anattāvāda': 'anattavāda', 'āsavakhaya': 'āsavakkhaya',
    'byābangī': 'byābhaṅgī', 'ekālambana': 'ekālambaṇa', 'hasitupādacitta': 'hasituppādacitta', 'hita-ajjhāsaya': 'hitajjhāsaya',
    'kārakasaṃgha': 'kārakasaṅgha', 'lokuttarajhāna': 'lokuttarajjhāna', 'maññussava': 'maññassava', 'neyyο': 'neyya',
    'odhastapatodο': 'odhastapatoda', 'okkappaniya': 'okappaniya', 'paṭibhāṇavantu': 'paṭibhānavant', 'pātavyatā': 'pātabyatā',
    'samajīvikata': 'samajīvitā', 'sammanati': 'sammannati', 'sanimita': 'sanimitta', 'saññīvādο': 'saññīvāda',
    'sarīrapaṭijagana': 'sarīrapaṭijaggana', 'satisammoha': 'satisamoha', 'saṃvegavattu': 'saṃvegavatthu',
    'sāṭiyagāhāpaka': 'sāṭiyaggāhāpaka', 'tadārammanacitta': 'tadārammaṇacitta', 'udakācama': 'udakācamana',
    'upatthambaka': 'upatthambhaka', 'upatthambakakamma': 'upatthambhakakamma', 'upekkhindiriya': 'upekkhindriya',
    'vassavuttha': 'vassaṃvuṭṭha', 'vipaṭisāra': 'vippaṭisāra', 'votthapānacitta': 'voṭṭhabbanacitta', 'vuṭṭhite aruṇe': 'uṭṭhite aruṇe',
    'yathākammūpagata ñāṇa': 'yathākammūpagañāṇa'}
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
    seqs, cnt = [], {'mul': C.Counter(), 'att': C.Counter(), 'later': C.Counter()}
    for p in sorted(glob.glob(os.path.join(cst, '*.xml'))):
        k = re.search(r'\.(mul|att)\.', p)
        k = k.group(1) if k else 'later'
        if k:
            for para in re.findall(r'<p\b[^>]*>(.*?)</p>', open(p, encoding='utf-16').read(), flags=re.S):
                s = bd.TOKEN.findall(bd.norm(bd.text(para)))
                seqs.append((k, s))
                cnt[k].update(s)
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
    found, none, dpd_only = [], [], {}

    def search(m):
        ws = [x for x in (re.sub(r"[^\w]", '', w) for w in m.split()) if x]
        hits = {k: C.Counter() for k in cnt}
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
                if len(q) == 1 and len(w) > 5:           # a word DPD does not have (a compound): by its stem and the usual endings
                    rx = re.compile('^' + re.escape(re.sub(r'(?:[aāiīuū]ṃ?|[oe])$', '', w)) + END + '$')
                    q |= {x for x in stems[w[:4]] if rx.match(x)}
                S.append(q)
            a = min(range(len(S)), key=lambda i: sum(len(idx.get(x, ())) for x in S[i]))
            for x in S[a]:
                for i, j in idx.get(x, ()):
                    k, s = seqs[i]
                    o = j - a
                    if o >= 0 and o + len(S) <= len(s) and all(s[o + t] in S[t] for t in range(len(S))):
                        hits[k][' '.join(s[o:o + len(S)])] += 1
        return ws, hits

    for m in sorted(miss):
        en = '; '.join(C.OrderedDict.fromkeys(x[0] for x in gl[m] if x[0]))
        el = '; '.join(C.OrderedDict.fromkeys(x[1] for x in gl[m] if x[1]))
        ws, hits = search(m)
        sp = ''
        if not any(hits.values()) and m in NEAR:
            sp = NEAR[m]
            ws, hits = search(sp)
        for w in (m, sp):                       # a headword of DPD that the collections do not have
            if w in full:
                dpd_only.setdefault(w, set()).update(x[2] for x in gl[m])
        r, c, l8 = (sum(hits[k].values()) for k in ('mul', 'att', 'later'))
        if r + c + l8:
            fs = [f for f, _ in sorted(sum(hits.values(), C.Counter()).items(), key=lambda q: (-q[1], q[0]))]
            found.append([m, en, el, 'phrase' if len(ws) > 1 else 'word', r, c, l8, sp, ' | '.join(fs)])
        elif m not in full and sp not in full:
            sug = []
            for w in ws:
                n = [x for x in near[b.fold(w)] | fidx[b.fold(w)] if x != w]
                if n and w not in idx:
                    sug.append(w + ' → ' + ' / '.join(sorted(n)[:3]))
            part = '' if len(ws) != 1 or len(ws[0]) < 7 else next((w for w in sorted(idx) if ws[0][:-1] in w), '')
            none.append([m, en, el, '; '.join(sug), part])
    for name, headr, rows in (('own-entries.csv', ['pali', 'english', 'greek', 'type', 'root', 'commentary', 'later', 'spelling', 'forms'], found),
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
    fm, phrases = {}, []
    for m in sorted(gl):                         # every phrase, also one that DPD has as a headword ("evaṃ me sutaṃ")
        if ' ' in m:
            ws, hits = search(m)
            if not any(hits.values()) and m in NEAR:
                ws, hits = search(NEAR[m])
            fs = [f for f, _ in sorted(sum(hits.values(), C.Counter()).items(), key=lambda q: (-q[1], q[0]))]
            for f in fs:
                fm[f] = sorted(set(fm.get(f, [])) | {x[2] for x in gl[m]})
            for x in gl[m]:
                phrases.append([rows[x[2]][0].strip(), x[0], x[1], 'phrase'] + [sum(hits[k].values()) for k in ('mul', 'att', 'later')] + [' | '.join(fs)])
    for r in rows:                               # a word with a note in brackets: its rendering beside that word, or in that work
        if ' ' not in b.head(r[0]) and re.search(r'[(\[<]', r[0]):
            phrases.append([r[0].strip(), r[1].strip(), r[2].strip(), 'in context', '', '', '', ''])
    with open(os.path.join(out, 'phrases.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['pali', 'english', 'greek', 'type', 'root', 'commentary', 'later', 'forms'])
        w.writerows(phrases)
    cell = lambda t: re.sub(r'\s+', ' ', str(t)).replace('|', '/').replace('<', '&lt;').strip()
    with open(os.path.join(out, 'PHRASES.md'), 'w', encoding='utf-8') as f:
        ph, cx = [x for x in phrases if x[3] == 'phrase'], [x for x in phrases if x[3] != 'phrase']
        f.write('# The phrases of Venerable Ñāṇadassana\n\nHow the Venerable renders these Pāli phrases. **A phrase goes before the single words in it:** where the '
                'phrase stands in a sentence, his rendering of the phrase is used, in the grammar of the sentence.\n\nMade from his glossary by '
                '`build_own_entries.py`; do not edit this page by hand. The same list with every form found in the texts: `phrases.csv`.\n\n'
                '## 1. Phrases (%d)\n\n"Places" counts the root texts and the commentaries; "–" means that the phrase was not found there in this form.\n\n'
                '| Pāli | English | Greek | Places |\n|---|---|---|---|\n' % len(ph))
        for x in ph:
            f.write('| %s | %s | %s | %s |\n' % (cell(x[0]), cell(x[1]), cell(x[2]), x[4] + x[5] or '–'))
        f.write('\n## 2. Words with their own rendering in one context (%d)\n\nThe brackets name the context: the word beside it, the subject, or the work. '
                'Elsewhere the word can have another rendering in the glossary.\n\n| Pāli (context) | English | Greek |\n|---|---|---|\n' % len(cx))
        for x in cx:
            f.write('| %s | %s | %s |\n' % tuple(cell(c) for c in x[:3]))
    print('phrases', len(ph), 'in context', len(cx), 'phrases found in the texts', sum(1 for x in ph if x[7]))
    for m, *_, fs in found:
        for f in fs.split(' | '):
            fm[f] = sorted(set(fm.get(f, [])) | {x[2] for x in gl[m]})
    json.dump({'v': 1, 'source': os.path.basename(xlsx), 'source_sha256': hashlib.sha256(open(xlsx, 'rb').read()).hexdigest(), 'rows': rows,
               'lemma': {l: sorted({x[2] for x in pref.get(l, [])} | dpd_only.get(l, set())) for l in set(pref) | set(dpd_only)}, 'forms': fm},
              open(os.path.join(out, 'lookup.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print(len(miss), 'entries without a DPD headword in the texts:', len(found), 'found,', len(none), 'not found')
    print(C.Counter((x[3], 'root' if x[4] else 'commentary' if x[5] else 'later texts only') for x in found), 'in DPD only:', len(miss) - len(found) - len(none))
    return found, none


if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
