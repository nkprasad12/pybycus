""" Beta code translation tables. """

import unicodedata


_GREEK_DIACRITICS = frozenset(")(/\\=+|?")
_GREEK_DIACRITIC_ORDER = {
    ')': 0,   # smooth breathing
    '(': 0,   # rough breathing
    '+': 0,   # diaeresis
    '/': 1,   # acute
    '\\': 1,  # grave
    '=': 1,   # circumflex
    '|': 2,   # iota subscript
    '?': 3,   # combining dot below
}
_LATIN_VOWELS = frozenset("aAeEiIoOuUyY")
_ALLOWED_SCOPES = frozenset((0, 1, 43))
_ALLOWED_FONTS = frozenset((0, 1, 3, 7))
_ALLOWED_AT = frozenset((0, 1, 6, 8))
_ALLOWED_ANGLE = frozenset((0, 30))
_STRICT_BRACKETS = frozenset((0, 2))
_QUOTE_LEFT_OPEN = frozenset("([{\u27E8\u2014\u2013\u2010-")
_QUOTE_LEFT_CLOSE = frozenset(".,;:!?)]\u27E9")
_QUOTE_RIGHT_CLOSE = frozenset(".,;:!?)]_-")
_QUOTE_RIGHT_OPEN = frozenset("([{")
_ZERO_WIDTH_ESCAPES = frozenset("$&@{}<>")


def _is_greek_letter(ch):
    """ Return True if ch is a Greek letter (excluding Greek punctuation). """
    return (
        ('\u0370' <= ch <= '\u03FF' or '\u1F00' <= ch <= '\u1FFF')
        and unicodedata.category(ch).startswith('L')
    )


def _prev_base_char(out):
    """ Return the most recent non-combining (non-Mn) character in `out`, or None. """
    j = len(out) - 1
    while j >= 0 and unicodedata.category(out[j]) == 'Mn':
        j -= 1
    return out[j] if j >= 0 else None


def _classify_quote_left(out):
    """ Classify the left context of a quotation mark as 'open', 'close', or 'neutral'. """
    prev = _prev_base_char(out)
    if prev is None or prev.isspace() or prev in _QUOTE_LEFT_OPEN:
        return "open"
    cat = unicodedata.category(prev)
    if cat[0] in ("L", "N") or prev in _QUOTE_LEFT_CLOSE:
        return "close"
    return "neutral"


def _classify_quote_right(string, pos, alphabet):
    """ Classify the right context of a quotation mark in raw Beta Code. """
    n = len(string)
    j = pos
    cur_alpha = alphabet
    while j < n:
        ch = string[j]
        if ch in _ZERO_WIDTH_ESCAPES:
            j += 1
            while j < n and string[j].isdigit():
                j += 1
            if j < n and string[j] == '`':
                j += 1
            if ch == '$':
                cur_alpha = "g"
            elif ch == '&':
                cur_alpha = "l"
            continue
        if ch.isspace():
            return "close"
        if ch == '[':
            return "open"
        if ch == ']':
            return "close"
        if ch in ('%', '#', '"', '^'):
            return "neutral"
        if ch.isalpha() or ch.isdigit() or (cur_alpha == "g" and ch == '*'):
            return "open"
        if ch in _QUOTE_RIGHT_OPEN:
            return "open"
        if ch in _QUOTE_RIGHT_CLOSE:
            return "close"
        return "neutral"
    return "close"


class BetaCode:
    """ This class converts Beta Code to UTF-8.

    It was written based on:
    "The TLG® Beta Code Manual", last updated January 14, 2016, tlg@uci.edu
    http://stephanus.tlg.uci.edu/encoding/BCM.pdf """

    # 1. Alphabets and Basic Punctuation

    # Section 1 outlines the characters used to represent the alphabets, basic
    # punctuation and basic font formatting. (Beta Codes Categories $ and %)

    # 1.1 Greek
    ALPHABET_GREEK = {
        '*A': '\u0391',
        'A': '\u03B1',
        '*B': '\u0392',
        'B': '\u03B2',
        '*C': '\u039E',
        'C': '\u03BE',
        '*D': '\u0394',
        'D': '\u03B4',
        '*E': '\u0395',
        'E': '\u03B5',
        '*F': '\u03A6',
        'F': '\u03C6',
        '*G': '\u0393',
        'G': '\u03B3',
        '*H': '\u0397',
        'H': '\u03B7',
        '*I': '\u0399',
        'I': '\u03B9',
        '*K': '\u039A',
        'K': '\u03BA',
        '*L': '\u039B',
        'L': '\u03BB',
        '*M': '\u039C',
        'M': '\u03BC',
        '*N': '\u039D',
        'N': '\u03BD',
        '*O': '\u039F',
        'O': '\u03BF',
        '*P': '\u03A0',
        'P': '\u03C0',
        '*Q': '\u0398',
        'Q': '\u03B8',
        '*R': '\u03A1',
        'R': '\u03C1',
        '*S': '\u03A3',
        'S': '\u03C3', # or 03C2
        'S1': '\u03C3',
        'S2': '\u03C2',
        '*S3': '\u03F9',
        'S3': '\u03F2',
        '*T': '\u03A4',
        'T': '\u03C4',
        '*U': '\u03A5',
        'U': '\u03C5',
        '*V': '\u03DC',
        'V': '\u03DD',
        '*W': '\u03A9',
        'W': '\u03C9',
        '*X': '\u03A7',
        'X': '\u03C7',
        '*Y': '\u03A8',
        'Y': '\u03C8',
        '*Z': '\u0396',
        'Z': '\u03B6',
        ')': '\u0313',
        '(': '\u0314',
        '/': '\u0301',
        '=': '\u0342',
        '\\': '\u0300',
        '+': '\u0308',
        '|': '\u0345',
        '?': '\u0323',
        '.': '\u002E',
        ',': '\u002C',
        ':': '\u00B7',
        ';': '\u003B',
        "'": '\u2019',
        '-': '\u2010',
        '_': '\u2014',
    }

    # 1.2 Latin
    ALPHABET_LATIN = {
        'A': '\u0041',
        'a': '\u0061',
        'B': '\u0042',
        'b': '\u0062',
        'C': '\u0043',
        'c': '\u0063',
        'D': '\u0044',
        'd': '\u0064',
        'E': '\u0045',
        'e': '\u0065',
        'F': '\u0046',
        'f': '\u0066',
        'G': '\u0047',
        'g': '\u0067',
        'H': '\u0048',
        'h': '\u0068',
        'I': '\u0049',
        'i': '\u0069',
        'J': '\u004A',
        'j': '\u006A',
        'K': '\u004B',
        'k': '\u006B',
        'L': '\u004C',
        'l': '\u006C',
        'M': '\u004D',
        'm': '\u006D',
        'N': '\u004E',
        'n': '\u006E',
        'O': '\u004F',
        'o': '\u006F',
        'P': '\u0050',
        'p': '\u0070',
        'Q': '\u0051',
        'q': '\u0071',
        'R': '\u0052',
        'r': '\u0072',
        'S': '\u0053',
        's': '\u0073',
        'T': '\u0054',
        't': '\u0074',
        'U': '\u0055',
        'u': '\u0075',
        'V': '\u0056',
        'v': '\u0076',
        'W': '\u0057',
        'w': '\u0077',
        'X': '\u0058',
        'x': '\u0078',
        'Y': '\u0059',
        'y': '\u0079',
        'Z': '\u005A',
        'z': '\u007A',
        '-': '\u2010',
        '_': '\u2014',
    }

    # 1.3 Coptic
    ALPHABET_COPTIC = {
    }

    # 1.4 Hebrew
    ALPHABET_HEBREW = {
    }

    ALPHABET = {'g': ALPHABET_GREEK, 'l': ALPHABET_LATIN}

    # 1.5 $ and & – Text Styles

    def process_dollar(self, mod, *, strict=False):
        """ Process beta code starting with $. """
        if strict and mod != 0:
            raise ValueError(f"Unknown Beta Code escape '${mod}'")
        self._alphabet = "g"
        self._font = None
        return ""

    def process_ampersand(self, mod, *, strict=False):
        """ Process beta code starting with &. """
        if strict and mod not in _ALLOWED_FONTS:
            raise ValueError(f"Unknown Beta Code escape '&{mod}'")
        self._alphabet = "l"
        self._font = mod if mod in (1, 3, 7) else None
        return ""

    # 2. Formatting Beta Codes

    # Section 2 outlines the further Beta Code escapes for page formatting, text
    # markup and text formatting. (Beta Code Categories ^, @, { and <)

    # 2.1 ^ and @ – Page Formatting

    def process_hat(self, mod, *, strict=False):
        """ Process beta code starting with ^. """
        if strict:
            raise ValueError(f"Unknown Beta Code escape '^{mod}'")
        # Blank Quarter Space
        return " " * int(mod / 4)

    def process_at(self, mod, *, strict=False):
        """ Process beta code starting with @. """
        if strict and mod not in _ALLOWED_AT:
            raise ValueError(f"Unknown Beta Code escape '@{mod}'")
        return ""

    # 2.2 { – Textual Mark-Up

    def process_lcurly(self, mod, *, strict=False):
        """ Process beta code starting with {. """
        if strict and mod not in _ALLOWED_SCOPES:
            raise ValueError(f"Unknown Beta Code escape '{{{mod}'")
        if mod in _ALLOWED_SCOPES:
            self._scopes.append(mod)
        return ""

    def process_rcurly(self, mod, *, strict=False):
        """ Process beta code starting with }. """
        if strict and mod not in _ALLOWED_SCOPES:
            raise ValueError(f"Unknown Beta Code escape '}}{mod}'")
        for idx in range(len(self._scopes) - 1, -1, -1):
            if self._scopes[idx] == mod:
                del self._scopes[idx]
                return ""
        if strict:
            raise ValueError(f"Unmatched closing Beta Code scope '}}{mod}'")
        return ""

    # 2.3 < – Text Formatting

    def process_langle(self, mod, *, strict=False):
        """ Process beta code starting with <. """
        if strict and mod not in _ALLOWED_ANGLE:
            raise ValueError(f"Unknown Beta Code escape '<{mod}'")
        if mod in _ALLOWED_ANGLE:
            self._overline = True
        return ""

    def process_rangle(self, mod, *, strict=False):
        """ Process beta code starting with >. """
        if strict and mod not in _ALLOWED_ANGLE:
            raise ValueError(f"Unknown Beta Code escape '>{mod}'")
        if strict and not self._overline:
            raise ValueError(f"Unmatched closing overline escape '>{mod}'")
        if mod in _ALLOWED_ANGLE:
            self._overline = False
        return ""

    # 3. Further punctuation and characters

    # Section 3 outlines the further Beta Code escapes for punctuation and further
    # characters. (Beta Code Categories ", [, % and #)

    # 3.1 " – Quotation Marks
    ESCAPE_QUOTES = {
        0: {True:  '\u201C',     # “ Left Double Quotation Mark
            False: '\u201D'},    # ” Right Double Quotation Mark
        1: {True:  '\u201E',     # „ Left Low Double Quotation Mark
            False: '\u201E'},
        2: {True:  '\u201C',     # “ Right High Double Quotation Mark
            False: '\u201C'},
        3: {True:  '\u2018',     # ‘ Left Single Quotation Mark
            False: '\u2019'},    # ’ Right Single Quotation Mark
        4: {True:  '\u201A',     # ‚ Left Low Single Quotation Mark
            False: '\u201A'},
        5: {True:  '\u201B',     # ‛ Right High Single Quotation Mark
            False: '\u201B'},
        6: {True:  '\u00AB',     # « Left-Pointing Double Angle Quotation Mark
            False: '\u00BB'},    # » Right-Pointing Double Angle Quotation Mark
        7: {True:  '\u2039',     # ‹ Left-Pointing Single Angle Quotation Mark
            False: '\u203A'},    # › Right-Pointing Single Angle Quotation Mark
        8: {True:  '\u201C',     # “ Left High Double Quotation Mark
            False: '\u201E'},    # „ Right Low Double Quotation Mark
        # "50-"59 Papyrological Project Quotation Marks
        # "60-"69 Epigraphical Project Quotation Marks
    }

    def process_quotes(self, mod, *, strict=False, out=None, string=None, pos=None):
        """ Process beta code starting with ". """
        try:
            quotes = self.ESCAPE_QUOTES[mod]
        except KeyError:
            if strict:
                raise ValueError(f"Unknown Beta Code escape '\"{mod}'") from None
            print("!!! \"%s" % mod)
            return ""
        toggle_state = self._quote_state.get(mod, True)
        if quotes[True] == quotes[False] or out is None or string is None or pos is None:
            self._quote_state[mod] = not toggle_state
            return quotes[toggle_state]

        left_kind = _classify_quote_left(out)
        right_kind = _classify_quote_right(string, pos, self._alphabet)
        if left_kind == "open" and right_kind in ("open", "neutral"):
            chosen = True
            ambiguous = False
        elif right_kind == "open" and left_kind == "neutral":
            chosen = True
            ambiguous = False
        elif left_kind == "close" and right_kind in ("close", "neutral"):
            chosen = False
            ambiguous = False
        elif right_kind == "close" and left_kind == "neutral":
            chosen = False
            ambiguous = False
        else:
            chosen = toggle_state
            ambiguous = True
            self._ambiguous_quotes += 1

        if not ambiguous and chosen != toggle_state:
            self._context_vs_toggle_disagreements += 1
        self._quote_state[mod] = not chosen
        return quotes[chosen]

    # 3.2. [ – Brackets
    ESCAPE_LSQUARE = {
        0: '\u005B',     # [ Left Square Bracket
        1: '\u0028',     # ( Left Parenthesis
        2: '\u27E8',     # ⟨ Mathematical Left Angle Bracket
        3: '\u007B',     # { Left Curly Bracket
        4: '\u27E6',     # ⟦ Left White Square Bracket
        5: '\u2E44',     # ⌊ Left Low Corner Bracket
        6: '\u2E42',     # ⌈ Left High Corner Bracket
        7: '\u2E42',     # ⌈ Left High Corner Bracket
        8: '\u2E44',     # ⌊ Left Low Corner Bracket
        9: '\u2027',     # ‧ Hyphenation Point - Left Raised Dot Bracket
        10: '\u005B',     # [ Large Left Square Bracket
        11: '\u208D',     # ( Subscript Left Parentheses
        12: '\u2192',     # → Rightward Arrow - Left Arrow Bracket
        13: '\u005B',     # [ Italic Left Square Bracket
        14: '\u007c\u003a',     # |: Vertical Line and Colon - Left Hymn Refrain Bracket
        15: '',           # non-TLG Franklin Decipherment of Codes
        16: '\u27E6',     # ⟦ Left White Square Bracket
        17: '\u230A\u230A',     # ⌊⌊ Left Low White Corner Bracket
        18: '\u27EA',     # ⟪ Left Double Angle Bracket
        20: '\u23A7',     # ⎧ Left Curly Bracket Upper Hook
        21: '\u23AA',     # ⎪ Curly Bracket Extension
        22: '\u23A8',     # ⎨ Left Curly Bracket Middle Piece
        23: '\u23A9',     # ⎩ Left Curly Bracket Lower Hook
        30: '\u239B',     # ⎛ Left Parenthesis Upper Hook
        31: '\u239C',     # ⎜ Left Parenthesis Extension
        32: '\u239D',     # ⎝ Parenthesis Lower Hook
        33: '',           # non-TLG Parenthesis
        34: '',           # non-TLG Parenthesis
        35: '',           # non-TLG Papyrological Project Brackets
        50: '',           # non-TLG Rejected Text of Main Edition
        51: '',           # non-TLG Erased Text
        52: '',           # non-TLG Text Before Correction
        53: '',           # non-TLG Parenthesis
        54: '',           # non-TLG Epigraphical Project Brackets
        70: '\u2E02',     # ⸂ Left Substitution Bracket
        71: '\u2E04',     # ⸄ Left Dotted Substitution Bracket
        72: '\u2E09',     # ⸉ Left Transposition Bracket
        73: '\u2E0B',     # ⸋ Raised Square - Left Raised Omission Bracket
        80: '\u002F',     # / Solidus - Left Interlinear Addition Printed Inline
        81: '\u002F\u002F',     # // Solidus and Solidus - Left Marginal Addition Printed Inline
        # Next four characters were changed from \u2E4? to \u2E2?.
        82: '\u2E20',     # ⸠ Opening Editorial Deletion Bracket - Left Vertical Bar With Quill
        83: '\u2E21',     # ⸡ Opening Editorial Dittography Bracket - Right Vertical Bar With Quill
        84: '\u2E26', #􏰃⸦ Left Sideways U Bracket
        85: '\u2E28',     # (( Left Double Parenthesis
    }

    ESCAPE_RSQUARE = {
        0: '\u005D',     # ] Right Square Bracket
        1: '\u0029',     # ) Right Parenthesis
        2: '\u27E9',     # ⟩ Mathematical Right Angle Bracket
        3: '\u007D',     # } Right Curly Bracket
        4: '\u27E7',     # ⟧ Right White Square Bracket
        5: '\u2E45',     # ⌋ Right Low Corner Bracket
        6: '\u2E43',     # ⌉ Right High Corner Bracket
        7: '\u2E45',     # ⌋ Right High Corner Bracket
        8: '\u2E43',     # ⌉ Right Low Corner Bracket
        9: '\u2027',     # ‧ Hyphenation Point - Right Raised Dot Bracket
        10: '\u005D',     # ] Large Right Square Bracket
        11: '\u208E',     # ) Subscript Right Parentheses
        12: '\u2190',     # ← Leftward Arrow - Right Arrow Bracket
        13: '\u005D',     # ] Italic Right Square Bracket
        14: '\u003A\u007c',     # :| Colon and Vertical Line - Right Hymn Refrain Bracket
        15: '',           # non-TLG Franklin Decipherment of Codes
        16: '\u27E7',     # ⟧ Right White Square Bracket
        17: '\u230B\u230B',     # ⌋⌋ Right Low White Corner Bracket
        18: '\u27EB',     # ⟫ Right Double Angle Bracket
        20: '\u23AB',     # ⎫ Right Curly Bracket Upper Hook
        21: '\u23AA',     # ⎪ Curly Bracket Extension
        22: '\u23AC',     # ⎬ Right Curly Bracket Middle Piece
        23: '\u23AD',     # ⎭ Right Curly Bracket Lower Hook
        30: '\u239E',     # ⎞ Right Parenthesis Upper Hook
        31: '\u239F',     # ⎜ Right Parenthesis Extension
        # Next character was changed from \u32A0 for \23A0.
        32: '\u23A0',     # ⎠ Parenthesis Lower Hook
        33: '',           # non-TLG Parenthesis
        34: '',           # non-TLG Parenthesis
        35: '',           # non-TLG Papyrological Project Brackets
        50: '',           # non-TLG Rejected Text of Main Edition
        51: '',           # non-TLG Erased Text
        52: '',           # non-TLG Text Before Correction
        53: '',           # non-TLG Parenthesis
        54: '',           # non-TLG Epigraphical Project Brackets
        70: '\u2E03',     # ⸃ Right Substitution Bracket
        71: '\u2E05',     # ⸄ Right Dotted Substitution Bracket
        72: '\u2E0A',     # ⸊ Left Transposition Bracket
        73: '\u2E0C',     # ⸌ Left Raised Omission Bracket - Right Raised Omission Bracket
        80: '\u002F',     # / Solidus - Right Interlinear Addition Printed Inline
        81: '\u002F\u002F',     # // Solidus and Solidus - Right Marginal Addition Printed Inline
        # Next four characters were changed from \u2E4? to \u2E2?.
        82: '\u2E21',     # ⸡ Closing Editorial Deletion Bracket - Right Vertical Bar With Quill
        83: '\u2E20',     # ⸠ Closing Editorial Dittography Bracket - Left Vertical Bar With Quill
        84: '\u2E27', #􏰃⸧ Right Sideways U Bracket
        85: '\u2E29',     # )) Right Double Parenthesis
    }

    def process_lsquare(self, mod, *, strict=False):
        """ Process beta code starting with [. """
        if strict and mod not in _STRICT_BRACKETS:
            raise ValueError(f"Unknown Beta Code escape '[{mod}'")
        try:
            return self.ESCAPE_LSQUARE[mod]
        except KeyError:
            if strict:
                raise ValueError(f"Unknown Beta Code escape '[{mod}'") from None
            print("!!! [%s" % mod)
            return ""

    def process_rsquare(self, mod, *, strict=False):
        """ Process beta code starting with ]. """
        if strict and mod not in _STRICT_BRACKETS:
            raise ValueError(f"Unknown Beta Code escape ']{mod}'")
        try:
            return self.ESCAPE_RSQUARE[mod]
        except KeyError:
            if strict:
                raise ValueError(f"Unknown Beta Code escape ']{mod}'") from None
            print("!!! ]%s" % mod)
            return ""

    # 3.3 % – Additional Punctuation and Characters
    ESCAPE_PERCENT = {
        0: '\u2020',          # † Dagger / obelus / crux
        1: '\u0323',          # Combining Dot Below
        3: '/',               # Slash / verse boundary
        19: '\u2013',         # – En Dash
        40: '\u23D1',         # ⏑ Metrical Breve
        41: '\u2013',         # – Metrical Long
        42: '\u23D5',         # ⏕ Metrical Two Shorts Over One Long
        45: '\u23D3',         # ⏓ Metrical Short Over Long (anceps)
        46: '\u23D4',         # ⏔ Metrical Long Over Two Shorts
        145: '\u2013\u0301',  # –́ Metrical Long with Ictus
        146: '\u00B7',        # · Middle Dot
        149: '\u0328',        # Combining Ogonek (e-caudata)
        150: '|',             # Metrical foot/caesura divider
        160: '\u2212',        # − Minus Sign
    }

    def process_percent(self, mod, *, strict=False, out=None, prev_was_at=False):
        """ Process beta code starting with %. """
        if mod in (1, 26, 27):
            prev = _prev_base_char(out) if out else None
            is_after_letter = (
                not prev_was_at
                and prev is not None
                and unicodedata.category(prev).startswith('L')
            )
            if mod == 1:
                return '\u0323' if is_after_letter else '\u00B7'
            if mod == 26:
                return '\u0304' if is_after_letter else '\u00AF'
            return '\u0306' if is_after_letter else '\u02D8'
        if mod in self.ESCAPE_PERCENT:
            return self.ESCAPE_PERCENT[mod]
        if strict:
            raise ValueError(f"Unknown Beta Code escape '%{mod}'")
        return ""

    # 3.4. # – Additional Characters
    ESCAPE_HASH = {
        2: '\u03DB',              # ϛ Stigma
        150: '\u221E',            # ∞ Roman 1000
        209: '\u263E',            # ☾ Crescent moon
        1100: '\u2183',           # Ↄ Sicilicus
        1105: 'M\u030A',          # M̊ Modius
        1107: 'S\u0336S\u0336',   # S̶S̶ Sestertius
        1108: 'X\u0336',          # X̶ Denarius
        1109: '=',                # = Sextans
        1110: '\u2013',           # – Uncia
        1119: '\u0110',           # Đ 500
        1123: '\u0142',           # ł Barred l (Kł. / Iuł.)
        1125: '\u25D0',           # ◐ Half moon
        1126: '\u25CB',           # ○ Full moon
        1127: 'V\u0336',          # V̶ Quinarius
        1128: 'I\u0336I\u0336S\u0336',  # I̶I̶S̶ Sestertius
        1129: 'Z\u0336',          # Z̶ Congius
        1130: '\\',               # \ Sextula
        1131: '\\\\',             # \\ Binae sextulae
        1132: '\\\u0336',         # \̶ Dimidia sextula
        1133: '\u2108',           # ℈ Scruple
        1134: 'Q\u0336',          # Q̶ Quadrantal
        1135: '\uA76E',           # Ꝯ Hemina
        1136: '\u2112',           # ℒ Semuncia
    }

    def process_hash(self, mod, *, strict=False):
        """ Process beta code starting with #. """
        if mod in self.ESCAPE_HASH:
            return self.ESCAPE_HASH[mod]
        if strict:
            raise ValueError(f"Unknown Beta Code escape '#{mod}'")
        return ""

    ESCAPE_CODES = {
        '$': process_dollar,
        '&': process_ampersand,
        '^': process_hat,
        '@': process_at,
        '{': process_lcurly,
        '}': process_rcurly,
        '<': process_langle,
        '>': process_rangle,
        '"': process_quotes,
        '[': process_lsquare,
        ']': process_rsquare,
        '%': process_percent,
        '#': process_hash,
    }

    def __init__(self, string=None, default="l", *, line_scoped=True):
        """ Initialize a Beta Code decoder, optionally converting `string`.

        When `line_scoped=True` (default, matching PHI 5.3 corpus conventions),
        alphabet (`$`/`&`), Latin font (`&1`/`&3`/`&7`), and overline (`<`/`<30`)
        reset at the start of each `convert()`/`convert_spans()` call while brace
        scopes (`{N`) and quote state persist across lines. Pass `line_scoped=False`
        for streams where `$`/`&` persist across lines.
        """
        self._default_alphabet = default
        self._line_scoped = line_scoped
        self._alphabet = default
        self._quote_state = {}
        self._ambiguous_quotes = 0
        self._context_vs_toggle_disagreements = 0
        self._scopes = []
        self._font = None
        self._overline = False
        self._content = ""
        if string is not None:
            self._content = self.convert(string)

    @property
    def active_scopes(self):
        """ Return a tuple of currently open brace scope codes. """
        return tuple(self._scopes)

    @property
    def open_quote_codes(self):
        """ Return a sorted tuple of quote codes currently in open (odd) state. """
        return tuple(sorted(k for k, is_opening in self._quote_state.items() if not is_opening))

    @property
    def quote_stats(self):
        """ Return quote disambiguation counters for the current work/session. """
        return {
            "ambiguous": self._ambiguous_quotes,
            "contextVsToggleDisagreements": self._context_vs_toggle_disagreements,
        }

    def reset(self, alphabet=None):
        """ Reset all work-scoped and line-scoped decoder state. """
        if alphabet is not None:
            self._default_alphabet = alphabet
        self._alphabet = self._default_alphabet
        self._quote_state.clear()
        self._ambiguous_quotes = 0
        self._context_vs_toggle_disagreements = 0
        self._scopes.clear()
        self._font = None
        self._overline = False

    def reset_quotes(self):
        """ Reset quote open/close polarity state without changing scopes/alphabet. """
        self._quote_state.clear()

    def _current_style(self):
        scopes = tuple(sorted(set(self._scopes)))
        fonts = []
        if self._font is not None:
            fonts.append(self._font)
        if self._overline:
            fonts.append("overline")
        return (scopes, tuple(fonts))

    def _decode_chars(self, string, *, strict=False):
        """ Decode one line of Beta Code into parallel (out_chars, out_styles) lists. """
        if self._line_scoped:
            self._alphabet = self._default_alphabet
            self._font = None
            self._overline = False

        out = []
        styles = []
        bare_sigma_positions = []
        transparent_positions = set()
        prev_was_at = False

        def _emit(text):
            cur_style = self._current_style()
            for c in text:
                if unicodedata.category(c) == 'Mn' and styles:
                    styles.append(styles[-1])
                else:
                    styles.append(cur_style)
                out.append(c)

        i = 0
        n = len(string)
        while i < n:
            ch = string[i]
            if ch in self.ESCAPE_CODES:
                esc = ch
                i += 1
                mod = 0
                while i < n and string[i].isdigit():
                    mod = mod * 10 + int(string[i])
                    i += 1
                if i < n and string[i] == '`':
                    i += 1
                start = len(out)
                if esc == '%':
                    emitted = self.process_percent(
                        mod, strict=strict, out=out, prev_was_at=prev_was_at
                    )
                elif esc == '"':
                    emitted = self.process_quotes(
                        mod, strict=strict, out=out, string=string, pos=i
                    )
                else:
                    emitted = self.ESCAPE_CODES[esc](self, mod, strict=strict)
                if emitted:
                    _emit(emitted)
                if esc in ('[', ']'):
                    transparent_positions.update(range(start, len(out)))
                prev_was_at = (esc == '@')
            elif self._alphabet == "g" and ch == '*':
                prev_was_at = False
                j = i + 1
                pre_diacritics = []
                while j < n and string[j] in _GREEK_DIACRITICS:
                    pre_diacritics.append(string[j])
                    j += 1
                base_key = None
                if j + 1 < n and string[j:j + 2] == "S3":
                    base_key = "*S3"
                    j += 2
                elif j < n and ("*" + string[j]) in self.ALPHABET_GREEK:
                    base_key = "*" + string[j]
                    j += 1
                if base_key is not None:
                    _emit(self.ALPHABET_GREEK[base_key])
                    if pre_diacritics:
                        pre_diacritics.sort(key=lambda d: _GREEK_DIACRITIC_ORDER[d])
                        for d in pre_diacritics:
                            _emit(self.ALPHABET_GREEK[d])
                    i = j
                else:
                    _emit(ch)
                    i += 1
            elif self._alphabet == "g" and ch == 'S':
                prev_was_at = False
                if i + 1 < n and string[i + 1] in ("1", "2", "3"):
                    _emit(self.ALPHABET_GREEK[string[i:i + 2]])
                    i += 2
                else:
                    bare_sigma_positions.append(len(out))
                    _emit(self.ALPHABET_GREEK['S'])
                    i += 1
            elif self._alphabet == "l" and ch in ('/', '+', '=', '\\'):
                prev = _prev_base_char(out)
                if ch == '/':
                    if (
                        not prev_was_at
                        and prev is not None
                        and unicodedata.category(prev).startswith('L')
                    ):
                        _emit('\u0301')
                    else:
                        _emit('\u00B4')
                elif ch == '+':
                    if not prev_was_at and prev in _LATIN_VOWELS:
                        _emit('\u0308')
                    else:
                        _emit('+')
                elif ch == '=':
                    if not prev_was_at and prev in _LATIN_VOWELS:
                        _emit('\u0302')
                    elif prev_was_at or prev is None or prev.isspace():
                        _emit('\u02C6')
                    else:
                        _emit('=')
                else:  # '\\'
                    if not prev_was_at and prev in _LATIN_VOWELS:
                        _emit('\u0300')
                    else:
                        _emit('`')
                prev_was_at = False
                i += 1
            else:
                prev_was_at = False
                i += 1
                alphabet_table = self.ALPHABET[self._alphabet]
                if ch in alphabet_table:
                    _emit(alphabet_table[ch])
                else:
                    _emit(ch)

        for idx in bare_sigma_positions:
            j = idx + 1
            while j < len(out) and (
                unicodedata.category(out[j]) == 'Mn'
                or j in transparent_positions
            ):
                j += 1
            if j == len(out) or not (_is_greek_letter(out[j]) or out[j] == '\u2010'):
                out[idx] = '\u03C2'

        if strict and self._overline:
            raise ValueError("Unclosed overline escape '<' at end of line")

        return out, styles

    def convert(self, string, *, strict=False):
        """ Convert a Beta Code string to NFC-normalized UTF-8 using current state. """
        out, _styles = self._decode_chars(string, strict=strict)
        self._content = unicodedata.normalize("NFC", "".join(out))
        return self._content

    def convert_spans(self, string, *, strict=False):
        """ Convert a Beta Code line to a plain string or list of structural spans.

        Returns a plain NFC string when no scopes or fonts are active anywhere
        on the line. Otherwise returns a list of `str | dict` segments where
        styled/scoped dicts have shape `{"text": ..., "scopes": [...], "fonts": [...]}`
        (omitting empty `"scopes"` / `"fonts"` keys).
        """
        out, styles = self._decode_chars(string, strict=strict)
        if not out:
            self._content = ""
            return ""

        empty_style = ((), ())
        if all(st == empty_style for st in styles):
            text = unicodedata.normalize("NFC", "".join(out))
            self._content = text
            return text

        spans = []
        run_chars = [out[0]]
        run_style = styles[0]

        def _flush(chars, style):
            text = unicodedata.normalize("NFC", "".join(chars))
            if not text:
                return
            scopes, fonts = style
            if not scopes and not fonts:
                spans.append(text)
            else:
                seg = {"text": text}
                if scopes:
                    seg["scopes"] = list(scopes)
                if fonts:
                    seg["fonts"] = list(fonts)
                spans.append(seg)

        for ch, st in zip(out[1:], styles[1:]):
            if st == run_style:
                run_chars.append(ch)
            else:
                _flush(run_chars, run_style)
                run_chars = [ch]
                run_style = st
        _flush(run_chars, run_style)

        self._content = unicodedata.normalize("NFC", "".join(out))
        return spans

    def get(self):
        """ Get the result of the most recent conversion. """
        return self._content


def convert(string, default="l", *, strict=False):
    """ Converts Beta Code string to UTF-8. """
    dec = BetaCode(default=default)
    return dec.convert(string, strict=strict)
