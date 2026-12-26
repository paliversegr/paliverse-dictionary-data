#!/usr/bin/env python3
"""The Venerable's terms as preferred terms of the DPD headwords.

    python3 build_preferred_terms.py <folder with dn.json, mn.json, ...> <output.csv>

One row for each DPD headword that has an entry in the Venerable's glossary (glossary/Venerable*.xlsx, the newest):
pali (DPD headword without its number), english, greek. A headword with several entries gets them all, in the order
of the glossary, separated by "; ". The wording is never changed. The PaliVerse Dictionary plugin reads this CSV.
Entries whose headword DPD writes in another form are joined to DPD's headword: bhagavā is joined to bhagavant.
Entries that differ from DPD only in long and short vowels or dots are joined when just one DPD headword fits:
abhijjha is joined to abhijjhā. ALSO joins a few where DPD has both spellings: vedana is joined to vedanā.
Entries that DPD has no headword for (phrases, some compounds) are not in this CSV: see build_own_entries.py.
Needs openpyxl.
"""
import collections as C, csv, glob, json, os, re, sys, unicodedata
import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))


# DPD has these with short and long -a; checked one by one against DPD's meaning (26 Dec 2026).
# Not joined because the long form is another word: citta (Cittā, a nun), khema, sama, matta, paritta, uttara ...
ALSO = {w: [w[:-1] + 'ā'] for w in (
    'vedana paṭipada abhiñña anagāriya saddha cārika vicikiccha'
    ' dakkhiṇa nisajja upekkha seyya sikkhamāna rakkha saparidaṇḍa rathika vipassana'
    ' paññāpana mattika karuṇa pipāsa mudita'
    ' bhikkha dhovana abhivādana bibbohana chattupāhana talasattika kuhana citaka eja udakasuddhika muhuttika').split()}


def fold(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if not unicodedata.combining(c))


def norm(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFC', str(s)).lower().replace('ṁ', 'ṃ')).strip()


def head(p):
    """The headword without its number and without a note in brackets."""
    return re.sub(r'\s*\d+$', '', re.sub(r'\s*[(\[<].*$', '', norm(p))).strip()


def lemma(l):
    return re.sub(r'\s+\d+(\.\d+)?$', '', norm(l))


def main(src, out):
    gl, n = C.OrderedDict(), -1
    for r in openpyxl.load_workbook(sorted(glob.glob(os.path.join(HERE, 'glossary', 'Venerable*.xlsx')))[-1],
                                    read_only=True).active.iter_rows(min_row=2, values_only=True):
        if not (r[2] and str(r[2]).strip() and r[3] and str(r[3]).strip()):
            continue
        n += 1                                                   # the place of the row among the rows with Pāli and English
        if head(r[2]):
            for k in {head(x) for x in re.split(r'\s*[/,]\s*', re.sub(r'\(.*?\)', '', str(r[2])))} - {''}:  # "kiriya, kriya"
                gl.setdefault(k, []).append((str(r[3]).strip(), str(r[4] or '').strip(), n))
    lemmas, forms = set(), C.defaultdict(set)
    for name in json.load(open(os.path.join(HERE, 'sets.json'), encoding='utf-8')):
        d = json.load(open(os.path.join(src, name + '.json'), encoding='utf-8'))
        lemmas |= {lemma(h['l']) for h in d['hw'].values()}
        for f, e in d['forms'].items():
            if norm(f) in gl:
                forms[norm(f)] |= {lemma(d['hw'][str(i)]['l']) for i in e[0] if str(i) in d['hw']}
    near = C.defaultdict(set)
    for l in lemmas:
        near[fold(l)].add(l)
    rows, missing = C.OrderedDict(), []
    def add(l, k):
        for x in gl[k]:
            if x not in rows.setdefault(l, []):
                rows[l].append(x)
    for k in gl:
        if k in lemmas:
            add(k, k)
            for l in ALSO.get(k, []):
                add(l, k)
        if k.endswith('ā') and k[:-1] + 'ant' in lemmas and k[:-1] + 'ant' in forms[k]:
            add(k[:-1] + 'ant', k)
        elif k not in lemmas:
            if len(forms[k]) == 1:
                add(next(iter(forms[k])), k)
            elif len(near[fold(k)]) == 1 and next(iter(near[fold(k)])) not in gl:
                add(next(iter(near[fold(k)])), k)
            else:
                missing.append(k)
    with open(out, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['pali', 'english', 'greek'])
        for l in sorted(rows):
            one = lambda n: '; '.join(C.OrderedDict.fromkeys(x[n] for x in rows[l] if x[n]))
            w.writerow([l, one(0), one(1)])
    print(len(gl), 'headwords in the glossary;', len(rows), 'DPD headwords get a preferred term;', len(missing), 'have no DPD headword in the texts')
    return rows, missing, gl


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
