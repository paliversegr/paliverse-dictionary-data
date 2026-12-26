# The Venerable's glossary (Pāli, English, Greek)

The glossary of Venerable Ñāṇadassana Mahāthera for the PaliVerse translation of the Pāli Canon.
It is the first authority for how a Pāli term is rendered in English and in Greek.

## File

| File | Contents |
|---|---|
| `Venerable Nanadassana Glossary 20261226.xlsx` | Only the Venerable's entries. One sheet, 6,148 rows. |
| `preferred-terms.csv` | The same terms attached to DPD: one row for each DPD headword (`pali, english, greek`). Made by `build_preferred_terms.py`; never edit it by hand. It is the file for "PaliVerse glossary" in the settings of the PaliVerse Dictionary plugin, where the term stands above DPD's meaning. |
| `own-entries.csv` | The entries DPD has no headword for (phrases, compounds), with every form found in the root texts, commentaries and later works, and the spelling of the texts where it differs. Made by `build_own_entries.py`. The forms were found by a program and were not read one by one. |
| [`PHRASES.md`](PHRASES.md), `phrases.csv` | The Venerable's phrases and his renderings of them, and the words that have their own rendering in one context. `PHRASES.md` is for reading, `phrases.csv` also has every form found in the texts. |
| `lookup.json` | Both lists in one file for the audit tool: each DPD headword, word form and phrase with the rows of the glossary that belong to it. Made by `build_own_entries.py`. |
| `not-found.csv` | The entries found in no text and not in DPD, with the nearest spelling where there is one. A list for checking: nothing here was changed in the glossary. |

Columns of the Excel file: `Flag`, `Old Row`, `Pali` (C), `English` (D), `Greek` (E), `Notes`, `Row in version 8`.

- 5,738 entries have a Greek rendering.
- 410 entries are in red in version 8 and have no Greek rendering.
- One of these, `sayaṃ abhiññā sacchikatvā`, has no English yet, so 6,147 entries can be used.

A Pāli word can have more than one row, so read all the rows of a headword.

## Source

Taken unchanged from `Pali Canon Glossary 8 Fixed 20261125.xlsx` (25,050 rows), which this file
replaces on 26 December 2026. The other rows of version 8 are general dictionary entries and are not
the Venerable's: they are left out. Version 8 stays in the history of this repository
(commit 5e08b13).

## Licence

This folder is not covered by the licence note in the main README, which concerns the
Digital Pāḷi Dictionary data only.
