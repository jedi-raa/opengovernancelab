"""A person's name in the words of a form is left out (AGENTS.md, section 4, rule 3; issues #1160 and #1196).

A form's help text can say who to ask. ``without_people`` is used where the previews are made (``steps.formpreviews``) and by the privacy check over
the table and the exported files, so that the two can never disagree on what a name is.
"""

from __future__ import annotations

import re

from law_graph_agent.private_persons import _GIVEN, NAME_LEFT_OUT, names_in

PHONE_LEFT_OUT = "(telefonnummer utelatt)"
_PHONE = re.compile(r"(?<!\d)(?:(?:\+|00)47 ?)?(?:\d{2} \d{2} \d{2} \d{2}|\d{3} \d{2} \d{3}|\d{8})(?!\d)")
# Two capitalised words or more after the word for a role, or after "kontakt" and "v/", are a name also when ``names_in`` does not know the first one,
# unless a word shows that it is a body or a register, or "kommune" and the like come after.
_BODY = (r"(?i:\w*(?:kommune|etaten|tilsynet|direktoratet|departementet|registeret|forvalteren|verket|vesenet|kontoret|senteret|banken|forbundet|foreningen"
         r"|avdeling(?:en)?|seksjon(?:en)?|sykehus(?:et)?|havn(?:a|en)?|tingrett(?:en)?|lagmannsrett(?:en)?|kirken?|sentralbyrå(?:et)?)"
         r"|statens|norges?|norsk|nav|nibio|altinn|kundeservice|helse|region|as|asa|sa|kf|sf)(?![\w-])")
_WORD = rf"(?!{_BODY})[A-ZÆØÅ][\w-]+"
_PARTICLE = r"(?:(?:von|van|de|du|der|la|af|den|da) )*"   # "von" and the like inside a name
_NAMED = rf"{_WORD}(?: (?:[A-ZÆØÅ]\.|{_PARTICLE}{_WORD})){{1,4}}(?! ?(?:[A-ZÆØÅ]|{_BODY}|fylke|universitet|sykehus))(?![\w-])"
_ROLE = r"(?i:saksbehandler(?:en)?|saksansvarlig|fagansvarlig|kontaktperson(?:en)?|(?:senior|spesial|fag)?rådgiver(?:en)?|(?:første|senior)?konsulent(?:en)?)"
# A colon or a dash after the word for a role, and then perhaps a line break, before the name.
_SEP = r"[ \t]*[:–—-][ \t]*(?:\n[ \t]*)?"
# Before a name: the word for a role, alone or with a few words more and a colon ("Kontaktperson i kommunen:"), "kontakt", "behandlet av" or "v/".
_STRONG = rf"\b(?:(?:{_ROLE}|(?i:kontakt))(?: [a-zæøå]+){{1,3}}{_SEP}|{_ROLE}(?: er| heter)?(?:{_SEP}| er | heter )|(?i:kontakt)(?: med)?{_SEP}|(?i:behandlet av){_SEP})"
_LEAD = rf"(?:{_STRONG}|\b{_ROLE}[ ,]+|\b(?i:kontakt)(?: med)? |[vV]/ ?)"
_IN_A_ROLE = re.compile(rf"({_LEAD})({_NAMED})")
# One word alone after a strong lead is a name only when it is a known first name: a word the list does not know can be a body or a role
# ("Rektor", "Lånekassen"). A name in lower case is taken when it starts with a known first name that is not also an everyday word.
_GIVEN_RE = "|".join(_GIVEN)
_EVERYDAY = {"per", "else", "dag", "odd", "mark", "finn", "bent", "tone", "stein", "liv", "gro", "rune", "frank", "tom", "kim", "eva"}
_LOW_GIVEN = "|".join(sorted({g.lower() for g in _GIVEN} - _EVERYDAY))
_SMALL = r"(?:og|eller|i|på|hos|for|til|med|som|er|kan|vil|skal|om|av|fra|ved|tlf|telefon|e-post|epost)"
_ONE_NAME = re.compile(
    rf"({_STRONG})((?:{_GIVEN_RE})(?![\w-])|(?:{_LOW_GIVEN})(?: (?!{_SMALL}(?![\w-]))[a-zæøå][\w-]*){{0,2}}(?![\w-]))")


def without_people(text: str | None) -> str | None:
    """The text with NAME_LEFT_OUT in the place of each person's name, and without a phone number on the same line, which is then that person's."""
    if not text:
        return text
    out = _IN_A_ROLE.sub(lambda m: m[1] + NAME_LEFT_OUT, text)
    out = _ONE_NAME.sub(lambda m: m[1] + NAME_LEFT_OUT, out)
    for name in sorted(names_in(out), key=len, reverse=True):
        out = out.replace(name, NAME_LEFT_OUT)
    return text if out == text else "\n".join(_PHONE.sub(PHONE_LEFT_OUT, line) if NAME_LEFT_OUT in line else line for line in out.split("\n"))
