#!/usr/bin/env python3
"""Build a DPD data file for the audit tool that holds the words of the commentaries too.

Usage: build_audit_data.py DPD_DB CST_ROMN_DIR SET OUT_JSON        (SET is a name of sets.json, for example dn)

The files of the daily release (build_all.py) hold only the word forms of the root texts, which is what the website
needs. An audit also reads the commentary, so this file is made from the root texts and their commentaries
(Aṭṭhakathā) together, in the same format. It is not part of the release, and the website does not read it.
The commentaries print a quoted word in bold and its ending -ti in plain type (<hi rend="bold">pītī</hi>ti). Such a word is
read whole here, and the parts of every deconstruction of DPD are taken along, not of the first one only.
"""
import json
import os
import sys

import build_data

HERE = os.path.dirname(os.path.abspath(__file__))


def main(db, cst_dir, name, out):
    stems = json.load(open(os.path.join(HERE, "sets.json"), encoding="utf-8"))[name]
    paths = [os.path.join(cst_dir, s + ".mul.xml") for s in stems]
    # s0101m is the root text, s0101a its commentary. Only a set whose files pair up like this can be built here.
    paths += [os.path.join(cst_dir, s[:-1] + "a.att.xml") for s in stems]
    missing = [p for p in paths if not os.path.exists(p)]
    if missing:
        sys.exit(f"{name}: not found: {', '.join(missing)}")
    print(name, build_data.main(db, out, paths, audit=True))


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
