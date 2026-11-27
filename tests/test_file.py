"""Unit tests for pybycus.file, pybycus.txt, pybycus.idt, and pybycus.authtab."""

import os
import struct
import tempfile
import unittest

import pybycus.authtab
import pybycus.file
import pybycus.idt
import pybycus.txt
from pybycus.file import _increment_id, slice_id_for_desc


def _encode_high_ascii(text):
    """Encode ASCII string with high bit set (as stored in Ibycus ID cstrings)."""
    return bytes(ord(c) | 0x80 for c in text) + b"\xff"


def _id_escape_cstring(level_byte, text):
    """Encode an 0xef <level> <cstring> 0xff ID field."""
    return bytes([0xef, level_byte]) + _encode_high_ascii(text)


def _id_literal(level_nibble, val):
    """Encode a literal 1..7 ID value for citation level 0x8..0xd."""
    assert 0x8 <= level_nibble <= 0xd and 1 <= val <= 7
    return bytes([(level_nibble << 4) | val])


def _id_ubyte7(level_nibble, val):
    """Encode a 7-bit binary ID value (right == 0x8)."""
    assert 0x8 <= level_nibble <= 0xd and 0 <= val <= 0x7f
    return bytes([(level_nibble << 4) | 0x8, val | 0x80])


def _id_ubyte7_cstring(level_nibble, val, suffix):
    """Encode a 7-bit binary + cstring ID value (right == 0xa)."""
    return bytes([(level_nibble << 4) | 0xa, val | 0x80]) + _encode_high_ascii(suffix)


def _id_cstring(level_nibble, text):
    """Encode a no-binary + cstring ID value (right == 0xf)."""
    return bytes([(level_nibble << 4) | 0xf]) + _encode_high_ascii(text)


def _id_same_bin_char(level_nibble, ch):
    """Encode right == 0xe (same binary value + new single ASCII char)."""
    return bytes([(level_nibble << 4) | 0xe, ord(ch) | 0x80])


def _id_inc(level_nibble):
    """Encode right == 0x0 (increment level)."""
    return bytes([(level_nibble << 4) | 0x0])


class _TempFileTestCase(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self._tmpdir.cleanup()

    def _write_bin(self, name, data):
        path = os.path.join(self._tmpdir.name, name)
        with open(path, "wb") as f:
            f.write(data)
        return path


class TestTxtWorkAndAuthorIsolation(_TempFileTestCase):
    def test_work_transition_clears_stale_citation_and_descriptor_levels(self):
        stream = b"".join([
            # Work 001: author 0474, work 001, abbr W1, author abbr Cic., x=2, y=3, z=4, desc 0xfa & 0xe3
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "001"),
            _id_escape_cstring(0x82, "W1"),
            _id_escape_cstring(0x83, "Cic."),
            _id_literal(0xa, 2),
            _id_literal(0x9, 3),
            _id_literal(0x8, 4),
            _id_escape_cstring(0xfa, "1"),
            _id_escape_cstring(0xe3, "comment"),
            b"Line in work 1",
            # Work 002: same author, new work 002, only y=1, z=1 (no x, no descriptors)
            _id_escape_cstring(0x81, "002"),
            _id_escape_cstring(0x82, "W2"),
            _id_literal(0x9, 1),
            b"Line in work 2",
            # Work 003: no 0x82 work abbr at all -> stale W2 must be cleared
            _id_escape_cstring(0x81, "003"),
            _id_literal(0x8, 1),
            b"Line in work 3",
            b"\xf0\xfe\x00",
        ])
        path = self._write_bin("MULTI.TXT", stream)
        records = pybycus.txt.content(path)

        self.assertEqual(len(records), 3)

        id1, text1 = records[0]
        self.assertEqual(text1, "Line in work 1")
        self.assertEqual(id1[0x80], "0474")
        self.assertEqual(id1[0x81], "001")
        self.assertEqual(id1[0x82], "W1")
        self.assertEqual(id1[0x83], "Cic.")
        self.assertEqual(id1[0xa], "2")
        self.assertEqual(id1[0x9], "3")
        self.assertEqual(id1[0x8], "4")
        self.assertEqual(id1[0xfa], "1")
        self.assertEqual(id1[0xe3], "comment")

        id2, text2 = records[1]
        self.assertEqual(text2, "Line in work 2")
        self.assertEqual(id2[0x80], "0474")
        self.assertEqual(id2[0x81], "002")
        self.assertEqual(id2[0x82], "W2")
        self.assertEqual(id2[0x83], "Cic.")
        self.assertEqual(id2[0x9], "1")
        self.assertEqual(id2[0x8], "1")
        self.assertNotIn(0xa, id2)
        self.assertNotIn(0xfa, id2)
        self.assertNotIn(0xe3, id2)

        id3, text3 = records[2]
        self.assertEqual(text3, "Line in work 3")
        self.assertEqual(id3[0x80], "0474")
        self.assertEqual(id3[0x81], "003")
        self.assertNotIn(0x82, id3)
        self.assertNotIn(0x9, id3)
        self.assertEqual(id3[0x8], "1")

    def test_author_transition_clears_work_and_all_sublevels(self):
        stream = b"".join([
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "001"),
            _id_escape_cstring(0x82, "W1"),
            _id_escape_cstring(0x83, "Cic."),
            _id_literal(0xa, 3),
            _id_escape_cstring(0xfa, "note"),
            b"Author 1",
            # Switch author; new author uses work 001 without 0x82/0x83/0xa/0xfa
            _id_escape_cstring(0x80, "0475"),
            _id_escape_cstring(0x81, "001"),
            _id_literal(0x8, 1),
            b"Author 2",
        ])
        path = self._write_bin("AUTHORS.TXT", stream)
        records = pybycus.txt.content(path)

        self.assertEqual(len(records), 2)
        id2, text2 = records[1]
        self.assertEqual(text2, "Author 2")
        self.assertEqual(id2, {0x80: "0475", 0x81: "001", 0x8: "1"})

    def test_document_level_change_clears_descriptors(self):
        stream = b"".join([
            _id_escape_cstring(0x80, "0999"),
            _id_escape_cstring(0x81, "001"),
            _id_literal(0xd, 1),
            _id_escape_cstring(0xfa, "doc1-note"),
            b"Doc 1",
            _id_literal(0xd, 2),
            b"Doc 2",
        ])
        path = self._write_bin("DOCS.TXT", stream)
        records = pybycus.txt.content(path)

        self.assertEqual(records[0][0][0xfa], "doc1-note")
        self.assertNotIn(0xfa, records[1][0])
        self.assertEqual(records[1][0][0xd], "2")


class TestTxtStatefulBetaCode(_TempFileTestCase):
    def test_line_scoped_greek_resets_while_quotes_persist_within_work_and_reset_on_new_work(self):
        stream = b"".join([
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "001"),
            _id_literal(0x8, 1),
            b'Latin $"0*)ORE/STHS',
            _id_inc(0x8),
            b'$KAI\\ TURANNI/DOS"0& finit.',
            _id_inc(0x8),
            # Leave Greek and quote unclosed at end of work 001
            b'$"0LO/GOS',
            # New work 002 must reset quote polarity to open and alphabet to Latin
            _id_escape_cstring(0x81, "002"),
            _id_literal(0x8, 1),
            b'"0Salve"0',
        ])
        path = self._write_bin("GREEK.TXT", stream)
        records = pybycus.txt.content(path)

        self.assertEqual(records[0][1], "Latin “Ὀρέστης")
        self.assertEqual(records[1][1], "καὶ τυραννίδος” finit.")
        self.assertEqual(records[2][1], "“λόγος")
        self.assertEqual(records[3][1], "“Salve”")

    def test_same_work_block_header_preserves_quotes_and_descriptors(self):
        # At an 8KB block boundary within the same work, 0x80 and 0x81 are repeated
        # with identical values; quote state and descriptors must persist while $ is line-scoped.
        stream = b"".join([
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "001"),
            _id_escape_cstring(0xfa, "active-desc"),
            _id_literal(0x8, 1),
            b'$"0LO/GOS',
            # Simulated block boundary repeating same author & work
            b"\xfe",
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "001"),
            _id_literal(0x8, 2),
            b'$KAI/"0&',
        ])
        path = self._write_bin("BLOCK.TXT", stream)
        records = pybycus.txt.content(path)

        self.assertEqual(records[0][1], "“λόγος")
        self.assertEqual(records[1][1], "καί”")
        self.assertEqual(records[1][0][0xfa], "active-desc")

    def test_zero_padded_work_increment_followed_by_block_header_restate(self):
        # Real CIV files advance works with E0 81 (increment), then restate the
        # zero-padded literal "002" at the next 8KB block header.
        stream = b"".join([
            _id_escape_cstring(0x80, "MT"),
            _id_escape_cstring(0x81, "001"),
            _id_literal(0x8, 1),
            b"Genesis",
            # Increment 0x81: "001" -> "002" (must preserve zero-padding!)
            bytes([0xe0, 0x81]),
            _id_escape_cstring(0x82, "Exod"),
            _id_escape_cstring(0xfa, "n2"),
            _id_literal(0x8, 1),
            b'$"0A)RXH\\',
            # Next 8KB block header restating 80="MT", 81="002"
            b"\xfe",
            _id_escape_cstring(0x80, "MT"),
            _id_escape_cstring(0x81, "002"),
            _id_literal(0x8, 2),
            b'$KAI/"0',
        ])
        path = self._write_bin("CIV_INC.TXT", stream)
        records = pybycus.txt.content(path)

        self.assertEqual(len(records), 3)
        self.assertEqual(records[1][0][0x81], "002")
        self.assertEqual(records[1][0][0x82], "Exod")
        self.assertEqual(records[1][0][0xfa], "n2")
        self.assertEqual(records[1][1], "“ἀρχὴ")

        self.assertEqual(records[2][0][0x81], "002")
        self.assertEqual(records[2][0][0x82], "Exod")
        self.assertEqual(records[2][0][0xfa], "n2")
        self.assertEqual(records[2][1], "καί”")

    def test_numeric_work_id_unpadded_vs_padded_header_preserves_state(self):
        # Even if a file sets 0x81 via literal 2 ("2") and later restates "002",
        # numeric comparison treats them as the same work (preserving quote polarity & desc).
        stream = b"".join([
            _id_escape_cstring(0x80, "0474"),
            bytes([0xe2, 0x81]),  # 0x81 = "2"
            _id_escape_cstring(0xfa, "note"),
            _id_literal(0x8, 1),
            b'$"0LO/GOS',
            b"\xfe",
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "002"),
            _id_literal(0x8, 2),
            b'$KAI/"0&',
        ])
        path = self._write_bin("PADDED_EQ.TXT", stream)
        records = pybycus.txt.content(path)
        self.assertEqual(records[1][1], "καί”")
        self.assertEqual(records[1][0][0xfa], "note")


class TestFileIdParsingFixes(_TempFileTestCase):
    def test_raw_id_strings_preserve_ascii_hyphen(self):
        stream = b"".join([
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "001"),
            _id_ubyte7_cstring(0x8, 10, "-11"),
            b"Range line",
            _id_cstring(0x8, "39-40"),
            b"Range line 2",
        ])
        path = self._write_bin("HYPHEN.TXT", stream)
        records = pybycus.txt.content(path)

        self.assertEqual(records[0][0][0x8], "10-11")
        self.assertIn("-", records[0][0][0x8])
        self.assertNotIn("\u2010", records[0][0][0x8])
        self.assertEqual(records[1][0][0x8], "39-40")

    def test_right_0xe_same_binary_new_char(self):
        stream = b"".join([
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "001"),
            _id_ubyte7(0x8, 12),
            b"Line 12",
            _id_same_bin_char(0x8, "a"),
            b"Line 12a",
            _id_same_bin_char(0x8, "b"),
            b"Line 12b",
        ])
        path = self._write_bin("RIGHT0E.TXT", stream)
        records = pybycus.txt.content(path)

        self.assertEqual([r[0][0x8] for r in records], ["12", "12a", "12b"])

    def test_increment_id_helper(self):
        self.assertEqual(_increment_id(""), "1")
        self.assertEqual(_increment_id("1"), "2")
        self.assertEqual(_increment_id("99"), "100")
        # Zero-padding preserved
        self.assertEqual(_increment_id("001"), "002")
        self.assertEqual(_increment_id("009"), "010")
        self.assertEqual(_increment_id("099"), "100")
        self.assertEqual(_increment_id("999"), "1000")
        self.assertEqual(_increment_id("a09"), "a10")
        # Alphanumeric suffixes
        self.assertEqual(_increment_id("12a"), "12b")
        self.assertEqual(_increment_id("pr"), "ps")
        # Hyphenated ranges and TLG 0137.001 special case
        self.assertEqual(_increment_id("1-2"), "1-3")
        self.assertEqual(_increment_id("10-11"), "10-12")
        self.assertEqual(_increment_id("39-40"), "40")
        self.assertEqual(_increment_id("39\u201040"), "40")
        # Prefixed / dotted numbers
        self.assertEqual(_increment_id("f12"), "f13")
        self.assertEqual(_increment_id("1.2"), "1.3")
        # Non-alphanumeric endings (real PHI shapes) must not emit junk ASCII
        self.assertEqual(_increment_id("11-20(7-14)"), "11-20(7-15)")
        self.assertEqual(_increment_id("(-14]"), "(-15]")
        self.assertEqual(_increment_id("pr."), "pr.")

    def test_right_0x0_range_increment_in_stream(self):
        stream = b"".join([
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "001"),
            _id_ubyte7_cstring(0x8, 10, "-11"),
            b"First",
            _id_inc(0x8),
            b"Second",
            _id_same_bin_char(0x8, "a"),
            b"Third",
            _id_inc(0x8),
            b"Fourth",
        ])
        path = self._write_bin("INC.TXT", stream)
        records = pybycus.txt.content(path)

        self.assertEqual([r[0][0x8] for r in records], ["10-11", "10-12", "10a", "10b"])

    def test_unpadded_eof_after_text(self):
        stream = b"".join([
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "001"),
            _id_literal(0x8, 1),
            b"Final line without padding",
        ])
        path = self._write_bin("UNPADDED_TEXT.TXT", stream)
        records = pybycus.txt.content(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0][1], "Final line without padding")

    def test_unpadded_eof_after_id(self):
        stream = b"".join([
            _id_escape_cstring(0x80, "0474"),
            _id_escape_cstring(0x81, "001"),
            _id_literal(0x8, 1),
            b"Line 1",
            _id_inc(0x8),
        ])
        path = self._write_bin("UNPADDED_ID.TXT", stream)
        records = pybycus.txt.content(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0][1], "Line 1")

    def test_unterminated_cstring_at_eof(self):
        # Missing 0xff terminator at EOF must not infinite-loop
        stream = bytes([0xef, 0x80]) + bytes(ord(c) | 0x80 for c in "0474")
        path = self._write_bin("UNTERM_CSTR.TXT", stream)
        f = pybycus.file.File(path)
        try:
            level, _ = f.read_id()
            self.assertEqual(level, 0x80)
            self.assertEqual(f._id[0x80], "0474")
        finally:
            f._f.close()


class TestSliceIdForDesc(unittest.TestCase):
    def test_slice_citation_levels_only(self):
        record_id = {
            0x80: "0474",
            0x81: "002",
            0x82: "W2",
            0x83: "Cic.",
            0xa: "99",
            0x9: "2",
            0x8: "15",
            0xfa: "1",
        }
        desc = {0: "line", 1: "book"}
        self.assertEqual(
            slice_id_for_desc(record_id, desc),
            {0x9: "2", 0x8: "15"},
        )

    def test_slice_with_metadata(self):
        record_id = {
            0x80: "0474",
            0x81: "002",
            0x82: "W2",
            0x83: "Cic.",
            0xa: "99",
            0x9: "2",
            0x8: "15",
            0xfa: "1",
        }
        desc = {0: "line", 1: "book"}
        self.assertEqual(
            slice_id_for_desc(record_id, desc, include_metadata=True),
            {0x80: "0474", 0x81: "002", 0x82: "W2", 0x83: "Cic.", 0x9: "2", 0x8: "15"},
        )

    def test_slice_document_type_work(self):
        record_id = {
            0x80: "0999",
            0x81: "001",
            0xd: "42",
            0x8: "1",
            0xfa: "note",
        }
        desc = {0: "doc"}
        self.assertEqual(
            slice_id_for_desc(record_id, desc, document=True),
            {0xd: "42"},
        )
        self.assertEqual(
            slice_id_for_desc(record_id, desc, include_metadata=True, document=True),
            {0x80: "0999", 0x81: "001", 0xd: "42"},
        )


class TestIdtAndAuthtabCompat(_TempFileTestCase):
    def test_idt_parses_raw_ids_and_beta_code_titles(self):
        anam = b"Cicero"
        wnam = b"De $*)ORE/STHS&"
        desc0 = b"line"
        desc1 = b"book"
        stream = b"".join([
            # Type 1: new author
            b"\x01", struct.pack(">HH", 0, 0), _id_escape_cstring(0x80, "0474"),
            # Type 16 id=0: author name
            bytes([16, 0, len(anam)]), anam,
            # Type 2: new work
            b"\x02", struct.pack(">HH", 0, 0), _id_escape_cstring(0x81, "001"),
            # Type 16 id=1: work name (with Beta Code)
            bytes([16, 1, len(wnam)]), wnam,
            # Type 17: desc levels 0 and 1
            bytes([17, 0, len(desc0)]), desc0,
            bytes([17, 1, len(desc1)]), desc1,
            # Type 0: EOF
            b"\x00",
        ])
        path = self._write_bin("LAT0474.IDT", stream)
        idt = pybycus.idt.content(path)

        self.assertEqual(idt["anum"], "0474")
        self.assertEqual(idt["anam"], "Cicero")
        self.assertIn("001", idt["works"])
        work = idt["works"]["001"]
        self.assertEqual(work["wnam"], "De Ὀρέστης")
        self.assertEqual(work["desc"], {0: "line", 1: "book"})

        # decode=False preserves raw Beta Code in IDT names
        raw_idt = pybycus.idt.content(path, decode=False)
        self.assertEqual(raw_idt["works"]["001"]["wnam"], "De $*)ORE/STHS&")
        self.assertEqual(raw_idt["works"]["001"]["desc"], {0: "line", 1: "book"})

    def test_authtab_parses_library_and_entries(self):
        stream = b"".join([
            b"*LAT", struct.pack(">I", 64), b"Latin Authors", b"\xff",
            b"LAT0474 Cicero", b"\x80", b"M. Tullius Cicero", b"\xff",
            b"*END", struct.pack(">I", 0),
        ])
        path = self._write_bin("AUTHTAB.DIR", stream)
        authtab = pybycus.authtab.content(path)

        self.assertEqual(len(authtab), 1)
        self.assertEqual(authtab[0]["name"], "*LAT")
        self.assertEqual(authtab[0]["title"], "Latin Authors")
        self.assertEqual(len(authtab[0]["entries"]), 1)
        self.assertEqual(authtab[0]["entries"][0]["id"], "LAT0474")
        self.assertEqual(authtab[0]["entries"][0]["name"], "Cicero")
        self.assertEqual(authtab[0]["entries"][0]["aliases"], ["M. Tullius Cicero"])


class TestRawNonDecodingMode(_TempFileTestCase):
    def test_txt_decode_false_preserves_raw_beta_escapes_and_id_isolation(self):
        raw_line1 = '&7LEMMA& {43$*)ORE/STHS&}43 %1 %19 #1110 @8 "0dictum"0 a-b'
        raw_line2 = '{1editor}1 [2supp]2 $LO/GOS&'
        raw_line3 = 'Work 2 raw %0 #150'
        stream = b"".join([
            _id_escape_cstring(0x80, "2349"),
            _id_escape_cstring(0x81, "005"),
            _id_literal(0x9, 1),
            _id_literal(0x8, 1),
            _id_escape_cstring(0xe3, "Serv."),
            _id_escape_cstring(0xfa, "1"),
            raw_line1.encode("ascii"),
            _id_inc(0x8),
            raw_line2.encode("ascii"),
            # Work transition must still clear stale levels and descriptors
            _id_escape_cstring(0x81, "006"),
            _id_literal(0x8, 1),
            raw_line3.encode("ascii"),
            b"\xf0\xfe\x00",
        ])
        path = self._write_bin("RAW.TXT", stream)

        raw_records = pybycus.txt.content(path, decode=False)
        self.assertEqual(len(raw_records), 3)
        self.assertEqual(raw_records[0][1], raw_line1)
        self.assertEqual(raw_records[0][0][0x80], "2349")
        self.assertEqual(raw_records[0][0][0x81], "005")
        self.assertEqual(raw_records[0][0][0x9], "1")
        self.assertEqual(raw_records[0][0][0x8], "1")
        self.assertEqual(raw_records[0][0][0xe3], "Serv.")
        self.assertEqual(raw_records[0][0][0xfa], "1")

        self.assertEqual(raw_records[1][1], raw_line2)
        self.assertEqual(raw_records[1][0][0x8], "2")
        self.assertEqual(raw_records[1][0][0xe3], "Serv.")

        # Work 006: stale 0x9, 0xe3, 0xfa cleared identically to decode=True
        self.assertEqual(raw_records[2][1], raw_line3)
        self.assertEqual(raw_records[2][0][0x81], "006")
        self.assertEqual(raw_records[2][0][0x8], "1")
        self.assertNotIn(0x9, raw_records[2][0])
        self.assertNotIn(0xe3, raw_records[2][0])
        self.assertNotIn(0xfa, raw_records[2][0])

        # Default decode=True behavior decodes all Stage 2 escapes
        decoded_records = pybycus.txt.content(path)
        self.assertEqual(
            decoded_records[0][1],
            "LEMMA Ὀρέστης \u00B7 \u2013 \u2013  “dictum” a\u2010b",
        )
        self.assertEqual(decoded_records[1][1], "editor \u27E8supp\u27E9 λόγος")
        self.assertEqual(decoded_records[2][1], "Work 2 raw \u2020 \u221E")
        # IDs match identically between decode=False and decode=True
        self.assertEqual(
            [r[0] for r in raw_records],
            [r[0] for r in decoded_records],
        )

    def test_file_read_string_and_read_nstring_decode_flag(self):
        data = b"$LO/GOS&" + b"\xff" + b"$KAI/&\x80\xfe"
        path = self._write_bin("READERS.BIN", data)

        f = pybycus.file.File(path)
        try:
            self.assertEqual(f.read_string(decode=False), "$LO/GOS&")
            self.assertEqual(f.read_ubyte(), 0xff)
            self.assertEqual(f.read_nstring(8, decode=False), "$KAI/&\x80\xfe")
        finally:
            f._f.close()

        f2 = pybycus.file.File(path)
        try:
            self.assertEqual(f2.read_string(decode=True), "λόγος")
            self.assertEqual(f2.read_ubyte(), 0xff)
            self.assertEqual(f2.read_nstring(6, decode=True), "καί")
        finally:
            f2._f.close()


if __name__ == "__main__":
    unittest.main()
