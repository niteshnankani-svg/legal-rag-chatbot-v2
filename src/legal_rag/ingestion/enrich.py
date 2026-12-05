"""Enrich (Step 9): find the sections each section refers to.

What: read every "section 103", "sections 32, 72 and 74", "sections 115 to 117"
      inside a section's text, work out which Act it points to, and store the
      links as section ids (["BNS-122", "BNSS-35"]) on the Section.
Why: the design fetches cross-referenced sections one hop out at answer time;
     v1 invented a referenced section's scope because it was never fetched.
Fails: never; a reference it cannot place (another law, a missing section)
       is left out, not guessed.
"""
import re

from legal_rag.ingestion.parse_models import Section

OUR_ACTS = {
    "Bharatiya Nyaya Sanhita": "BNS",
    "Bharatiya Nagarik Suraksha Sanhita": "BNSS",
    "Bharatiya Sakshya Adhiniyam": "BSA",
    "Digital Personal Data Protection Act": "DPDP",
}
# Any named law: capitalised words ending in Act / Code / Sanhita / Adhiniyam
LAW_NAME = re.compile(r"((?:[A-Z][A-Za-z]*\s+)+(?:of\s+(?:[A-Z][A-Za-z]*\s+)+)?"
                      r"(?:Act|Code|Sanhita|Adhiniyam))\b")
# "122", "122(1)", "32, 72 and 74", "180 or section 181", "115 to 117",
# "206 to 223 (both inclusive but excluding section 209)"
_ITEM = r"\d+[A-Z]?(?:\([^)]*\))*(?:\s*\(both inclusive[^)]*\))?"
_LIST = _ITEM + r"(?:\s*(?:,|and|or|to)\s*(?:sections?\s+)?" + _ITEM + r")*"
REFERENCE = re.compile(
    # 1: the numbers
    r"\bsections?\s+(" + _LIST + r")"
    r"(?:\s*\(read with sections?\s+(" + _LIST + r")\))?"               # 2: BNSS 243
    r"(?:,?\s+(?:(?:of|under)\s+(this\s+\w+|that\s+\w+|the\s+said\s+\w+"
    # 3: "of the X Act"
    r"|the\s+[A-Z][^,;.]*?(?:Act|Code|Sanhita|Adhiniyam))"
    # 4: "section 101 thereof"
    r"|(thereof)))?"
)
# Text between two references that keeps them in one list:
# "section 64 and sub-section (3) of section 331 of the Bharatiya Nyaya Sanhita"
CONNECTOR = re.compile(r"^(?:\s*(?:,|and|or|(?:punishable\s+)?under)\s*"
                       r"|\s*(?:clauses?|sub-sections?)\s*\([^)]*\)"
                       r"(?:\s*(?:,|and|or)\s*\([^)]*\))*\s*(?:of|or)?\s*)*$")
NUMBER = re.compile(r"(\d+[A-Z]?)(?:\([^)]*\))*")
RANGE = re.compile(r"(\d+)\s+to\s+(?:sections?\s+)?(\d+)")
EXCLUDING = re.compile(r"excluding sections?\s+(\d+[A-Z]?)")
# "the following sections of the Bharatiya Nyaya Sanhita, 2023, namely:— (i) sections 103 ..."
# names the law for every reference after it, up to the end of the sentence (BNSS 33, 34, 215)
NAMED_LIST = re.compile(r"following sections of (the [A-Z][^,;]*?(?:Act|Code|Sanhita|Adhiniyam))"
                        r"[^.;]{0,20}?namely[,:]?\W*")
# "namely, 103, 105, 111" (no word "section", BNSS 34)
BARE_LIST = re.compile(_LIST)
SENTENCE_END = re.compile(r"\.\s")


def act_of(name: str) -> str | None:
    """'the Bharatiya Nyaya Sanhita, 2023' -> 'BNS'; any other law -> None."""
    return next((code for full, code in OUR_ACTS.items() if full in name), None)


def tail_of(match: re.Match[str]) -> str:
    return (match.group(3) or match.group(4) or "").strip()


def law_named_by_list(text: str, position: int) -> str | None:
    """The law named by a "following sections of X, namely" lead-in that
    governs `position` (same sentence, before it)."""
    for lead in NAMED_LIST.finditer(text[:position]):
        if not SENTENCE_END.search(text[lead.end():position]):
            return lead.group(1)
    return None


def numbers_in(listed: str) -> list[str]:
    """'206 to 223 (both inclusive but excluding section 209)' -> 206..223 without 209."""
    excluded = set(EXCLUDING.findall(listed))
    listed = EXCLUDING.sub("", listed)
    numbers = NUMBER.findall(listed)
    for start, end in RANGE.findall(listed):
        numbers += [str(n) for n in range(int(start), int(end) + 1)]
    return [n for n in numbers if n not in excluded]


def references(act: str, text: str) -> list[str]:
    """Section ids that `text` (a section of `act`) refers to, in order.
    No law named: this Act. 'this Sanhita': this Act. 'that Sanhita',
    'the said Sanhita', 'thereof': the last law named before it; "sections of
    the X, namely, sections ...": X. A list like
    'section 64 and sub-section (3) of section 331 of the Bharatiya Nyaya
    Sanhita' shares the law named at its end. Any other law is left out."""
    matches = list(REFERENCE.finditer(text))
    found: list[str] = []
    for i, match in enumerate(matches):
        named = match                                  # the match whose tail names the law
        j = i
        while (not tail_of(named) and j + 1 < len(matches)
               and CONNECTOR.match(text[matches[j].end():matches[j + 1].start()])):
            j += 1
            named = matches[j]
        tail = tail_of(named)
        if not tail:
            tail = law_named_by_list(text, match.start()) or ""
        if not tail or tail.startswith("this"):
            target = act
        elif tail.startswith(("that", "the said", "thereof")):
            laws = LAW_NAME.findall(text[:named.start()])
            target = act_of(laws[-1]) if laws else act
        else:
            target = act_of(tail)
        if target is None:
            continue                                   # another law: not in our corpus
        found += [f"{target}-{n}" for n in numbers_in(
            f"{match.group(1)} {match.group(2) or ''}")]
    # "namely, 103, 105, ..." with no word "section"
    for lead in NAMED_LIST.finditer(text):
        bare = BARE_LIST.match(text, lead.end())
        target = act_of(lead.group(1))
        if bare and target:
            found += [f"{target}-{n}" for n in numbers_in(bare.group())]
    return list(dict.fromkeys(found))


def enrich(sections: list[Section]) -> list[Section]:
    """Add cross_refs to every section. `sections` holds all four Acts, so a
    link can be checked against the section it points to. Links to sections
    that do not exist, links to itself, and the references inside a section
    that amends other laws ("Amendments to certain Acts.") are left out."""
    known = {f"{s.act}-{s.number}" for s in sections}
    enriched: list[Section] = []
    for s in sections:
        own_id = f"{s.act}-{s.number}"
        refs: list[str] = []
        if not s.title.startswith("Amendment"):
            refs = [r for r in references(
                s.act, s.text) if r in known and r != own_id]
        enriched.append(s.model_copy(update={"cross_refs": refs}))
    return enriched
