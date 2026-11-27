""" File reading operations. """

import re
import pybycus.beta


def _bump_digits(match):
    """ Increment a regex-matched digit run while preserving zero-padding width. """
    digits = match.group(0)
    return str(int(digits) + 1).zfill(len(digits))


def _increment_id(value):
    """ Increment a citation ID string (numeric, alphanumeric suffix, or range). """
    if not value:
        return "1"
    if re.fullmatch(r"39[\-‐]40", value):
        return "40"
    if value[-1].isdigit():
        return re.sub(r"\d+$", _bump_digits, value)
    if value[-1].isascii() and value[-1].isalpha():
        return value[:-1] + chr(ord(value[-1]) + 1)
    matches = list(re.finditer(r"\d+", value))
    if matches:
        last = matches[-1]
        return value[:last.start()] + _bump_digits(last) + value[last.end():]
    return value


def _ids_equal(a, b):
    """ Compare author/work IDs, treating zero-padded numeric forms as equal. """
    if a == b:
        return True
    if a is not None and b is not None and a.isdigit() and b.isdigit():
        return (a.lstrip("0") or "0") == (b.lstrip("0") or "0")
    return False


def slice_id_for_desc(record_id, desc, *, include_metadata=False, document=False):
    """ Return a copy of `record_id` sliced to the citation levels declared in
    an IDT work's `desc` dict.

    For standard works (`document=False`), `desc` keys `0..4` (`z..v`) map to
    `File._id` keys `0x8..0xc`. For document-type works (`document=True`),
    `desc` key `0` maps to the `n`-level key `0xd` (per Ibycus IDT type 17).

    If `include_metadata` is True, also retain author/work header keys
    (`0x80..0x83`) when present in `record_id`.
    """
    if document:
        allowed = {0xd for level in desc if level == 0}
    else:
        allowed = {0x8 + level for level in desc if 0 <= level <= 4}
    if include_metadata:
        allowed.update((0x80, 0x81, 0x82, 0x83))
    return {k: v for k, v in record_id.items() if k in allowed}


class File:
    """ You may be able to use a standard software driver to
    locate the files in the directory and read the file data from
    the CD ROM, but your program will need to read the file in
    binary mode and extract the text records from the blocks
    according to the format information presented in this
    document. """

    def __init__(self, path):
        self._f = open(path, "rb")
        self._content = []
        self._id = {}
        self._beta = pybycus.beta.BetaCode()

    def content(self):
        """ Return the content of the file. """
        return self._content

    def peek_ubyte(self):
        """ Get next unsigned byte without moving the cursor. """
        byte = self._f.read(1)
        if byte == b'':
            return None
        self._f.seek(-1, 1)
        return int.from_bytes(byte, byteorder="big")

    def read_ubyte(self):
        """ Read unsigned byte from file. """
        return int.from_bytes(self._f.read(1), byteorder="big")

    def read_ubyte7(self):
        """ Read unsigned 7-bit byte from file. """
        return self.read_ubyte() & 0x7f

    def read_ushort(self):
        """ Read unsigned short from file. """
        return int.from_bytes(self._f.read(2), byteorder="big")

    def read_ushort14(self):
        """ Read unsigned 14-bit short from file. """
        return (self.read_ubyte7() << 7) | self.read_ubyte7()

    def read_uint(self):
        """ Read unsigned int from file. """
        return int.from_bytes(self._f.read(4), byteorder="big")

    def read_nstring(self, length, decode=True):
        """ Read string of length `length', optionally decoding Beta Code. """
        raw_bytes = self._f.read(length)
        if not decode:
            return raw_bytes.decode("latin-1")
        return pybycus.beta.convert(raw_bytes.decode("utf-8"))

    def read_cstring(self):
        """ Read raw 0xff-terminated ASCII ID string without Beta Code conversion.

        Preserves raw ASCII hyphens and any Beta Code escapes in citation IDs,
        author/work abbreviations (`0x82`/`0x83`), and descriptors (`>= 0xe0`).
        Callers that want decoded Unicode for abbreviations or descriptors
        should pass those values through `pybycus.beta.convert()`.
        """
        chars = []
        while True:
            b = self.peek_ubyte()
            if b is None or b == 0xff:
                break
            chars.append(chr(self.read_ubyte7()))
        return "".join(chars)

    def read_string(self, decode=True):
        """ Read 7-bit character string, optionally decoding with stateful Beta Code. """
        chars = []
        while True:
            b = self.peek_ubyte()
            if b is None or b > 0x7f:
                break
            chars.append(chr(self.read_ubyte()))
        raw = "".join(chars)
        if not decode:
            return raw
        return self._beta.convert(raw)

    def _clear_id_keys(self, predicate):
        """ Remove all keys from `self._id` matching `predicate`. """
        for k in [k for k in self._id if predicate(k)]:
            del self._id[k]

    # pylint: disable=R0912,R0915
    def read_id(self):
        """ Read ID data. """
        level = None
        token = None

        while True:
            b = self.peek_ubyte()
            if b is None or b <= 0x7f:
                break
            code = self.read_ubyte()
            left, right = (code & 0xf0) >> 4, code & 0x0f

            # Special code (not an ID): see below
            if left == 0xf:
                # end-of-ASCII-string
                if code == 0xff:
                    pass
                # end-of-block
                elif code == 0xfe:
                    pass
                # end-of-file
                elif code == 0xf0:
                    pass
                # exception start
                elif code == 0xf8:
                    pass
                # exception end
                elif code == 0xf9:
                    pass
                continue

            # Escape code: ID level will be found in next ID byte
            if left == 0xe:
                level = self.read_ubyte()
                if 0x80 <= level <= 0x83:
                    # 0x80 a-level author ID
                    # 0x81 b-level work ID
                    # 0x82 c-level work abbreviation
                    # 0x83 d-level author abbreviation
                    pass
                # Descriptive data
                #
                # The optional descriptor ID levels (a..z) are used
                # independently of levels a..d,n,v..z to hold comments or
                # descriptive information. They are not part of the citation
                # scheme and are not themselves hierarchical. The comment
                # contained in a descriptor ID level applies to all the text
                # lines that follow until the value of that descriptor level
                # changes or a change in the work or document level sets all the
                # descriptor levels to null. Their assignment (level 1, for
                # example, to indicate the location of a papyrus, or d to
                # indicate its date) is determined by the data preparer.
                # Although there are twenty-six possible descriptor ID levels
                # (a..z), PHI has used no more than eight in a single document.
                # PHI reserves the z descriptor level as a comment sequence
                # number within a work: in the display of continuous text (with
                # optimized ID's), it facilitates determining where the data
                # preparer intended a comment to appear but has no other
                # conventional meaning and is not part of the original comment.
                # These descriptors are not included in ID Table files.
                elif level in [0xe3, 0xe4, 0xec, 0xfa, 0xfb]:
                    # 0xe3 ?
                    # 0xe4 ?
                    # 0xec ?
                    # 0xfa ?
                    # 0xfb ?
                    pass
                else:
                    assert False
            # 0x8 z-level ID
            # 0x9 y-level ID
            # 0xa x-level ID
            # 0xb w-level ID
            # 0xc v-level ID
            # 0xd n-level ID
            elif 0x8 <= left <= 0xd:
                level = left

            prev_val = self._id.get(level)

            # increment the ID at this level
            if right == 0x0:
                self._id[level] = _increment_id(prev_val or "")
            # literal binary ID values
            elif 0x1 <= right <= 0x7:
                self._id[level] = str(right)
            # 7-bit binary value
            elif right == 0x8:
                self._id[level] = str(self.read_ubyte7())
            # 7-bit binary value + single ASCII character
            elif right == 0x9:
                self._id[level] = str(self.read_ubyte7()) + \
                                  chr(self.read_ubyte7())
            # 7-bit binary value + ASCII string
            elif right == 0xa:
                self._id[level] = str(self.read_ubyte7()) + \
                                  self.read_cstring()
            # 14-bit binary value
            elif right == 0xb:
                self._id[level] = str(self.read_ushort14())
            # 14-bit binary value + single ASCII character
            elif right == 0xc:
                self._id[level] = str(self.read_ushort14()) + \
                                  chr(self.read_ubyte7())
            # 14-bit binary value + ASCII string
            elif right == 0xd:
                self._id[level] = str(self.read_ushort14()) + \
                                  self.read_cstring()
            # same binary value + new single ASCII character
            elif right == 0xe:
                ch = chr(self.read_ubyte7())
                prev = prev_val or ""
                m = re.match(r"^(\d+)", prev)
                if m:
                    self._id[level] = m.group(1) + ch
                else:
                    self._id[level] = prev + ch
            # no binary value + ASCII string
            elif right == 0xf:
                self._id[level] = self.read_cstring()

            # Reset lower/stale levels and Beta Code state on author/work transitions
            if level == 0x80 and not _ids_equal(self._id[level], prev_val):
                self._clear_id_keys(
                    lambda k: k in (0x81, 0x82, 0x83) or (0x8 <= k <= 0xd) or k >= 0xe0
                )
                self._beta.reset()
            elif level == 0x81 and not _ids_equal(self._id[level], prev_val):
                self._clear_id_keys(
                    lambda k: k == 0x82 or (0x8 <= k <= 0xd) or k >= 0xe0
                )
                self._beta.reset()
            elif level == 0xd and not _ids_equal(self._id[level], prev_val):
                self._clear_id_keys(lambda k: k >= 0xe0)

            if 0x8 <= level <= 0xd:
                for i in range(0x8, level):
                    self._id[i] = "1"

        return level, token
