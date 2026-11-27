"""Unit tests for pybycus.beta."""

import unittest
import unicodedata

import pybycus.beta as beta
from pybycus.beta import BetaCode


class TestBetaCodeBackwardCompat(unittest.TestCase):
    def test_top_level_convert_latin(self):
        self.assertEqual(beta.convert("Salve, munde!"), "Salve, munde!")
        self.assertEqual(beta.convert("a-b_c"), "a\u2010b\u2014c")

    def test_top_level_convert_default_greek(self):
        self.assertEqual(beta.convert("LO/GOS", default="g"), "λόγος")

    def test_betacode_constructor_with_string_and_get(self):
        self.assertEqual(BetaCode("Salve").get(), "Salve")
        self.assertEqual(BetaCode("$LO/GOS&").get(), "λόγος")

    def test_latin_asterisk_preserved(self):
        # AUTHTAB.DIR library headers like *LAT and *END must not be mangled
        self.assertEqual(beta.convert("*END"), "*END")
        self.assertEqual(beta.convert("*LAT"), "*LAT")
        self.assertEqual(beta.convert("*A"), "*A")


class TestBetaCodeStateAndQuotes(unittest.TestCase):
    def test_stateful_multiline_greek(self):
        dec = BetaCode()
        self.assertEqual(dec.convert("Cicero: $*)ORE/STHS"), "Cicero: Ὀρέστης")
        self.assertEqual(dec.convert("KAI\\ TURANNI/DOS& finit."), "καὶ τυραννίδος finit.")
        self.assertEqual(dec.convert("Postea Latinum."), "Postea Latinum.")

    def test_reset_restores_alphabet_and_quotes(self):
        dec = BetaCode()
        self.assertEqual(dec.convert('$LO/GOS "0open'), "λόγος “open")
        dec.reset()
        self.assertEqual(dec.convert('"0Salve"0'), "“Salve”")

    def test_reset_with_explicit_alphabet(self):
        dec = BetaCode()
        dec.reset(alphabet="g")
        self.assertEqual(dec.convert("LO/GOS"), "λόγος")

    def test_reset_quotes_preserves_alphabet(self):
        dec = BetaCode()
        self.assertEqual(dec.convert('$LO/GOS "0'), "λόγος “")
        dec.reset_quotes()
        self.assertEqual(dec.convert('"0LO/GOS"0'), "“λόγος”")

    def test_unbalanced_quote_does_not_mutate_class_state(self):
        snapshot = {k: dict(v) for k, v in BetaCode.ESCAPE_QUOTES.items()}
        self.assertEqual(beta.convert('"0unclosed'), "“unclosed")
        self.assertEqual(beta.convert('"0next'), "“next")
        self.assertEqual(beta.convert('"3single'), "‘single")
        self.assertEqual(beta.convert('"3next'), "‘next")
        self.assertEqual(BetaCode.ESCAPE_QUOTES, snapshot)

    def test_separate_instances_have_isolated_state(self):
        d1 = BetaCode()
        d2 = BetaCode()
        self.assertEqual(d1.convert('$"0LO/GOS'), "“λόγος")
        # d2 must still be in Latin with opening quote state
        self.assertEqual(d2.convert('"0Salve"0'), "“Salve”")
        # d1 continues in Greek with closing quote state
        self.assertEqual(d1.convert('KAI/"0'), "καί”")

    def test_multiple_quote_styles_independent(self):
        dec = BetaCode()
        self.assertEqual(dec.convert('"0a "3b "6c "0d "3e "6f'), "“a ‘b «c ”d ’e »f")

    def test_phi_metadata_audit_quote_reset_compat(self):
        # Existing callers like phi_metadata_audit.py may assign entry["state"] = True
        # on BetaCode.ESCAPE_QUOTES.values(); ensure it does not error or break decoding.
        for entry in BetaCode.ESCAPE_QUOTES.values():
            entry["state"] = True
        try:
            dec = BetaCode()
            self.assertEqual(dec.convert('"0a'), "“a")
            self.assertEqual(dec.convert('b"0'), "b”")
        finally:
            for entry in BetaCode.ESCAPE_QUOTES.values():
                entry.pop("state", None)


class TestBetaCodeGreekCapitalsAndDiacritics(unittest.TestCase):
    def test_capitals_with_pre_diacritics(self):
        self.assertEqual(beta.convert("$*)O&"), "\u1F48")        # Ὀ
        self.assertEqual(beta.convert("$*(/A&"), "\u1F0D")       # Ἅ
        self.assertEqual(beta.convert("$*)A|&"), "\u1F88")       # ᾈ
        self.assertEqual(beta.convert("$*(R&"), "\u1FEC")        # Ῥ
        self.assertEqual(beta.convert("$*)W=|&"), "\u1FAE")      # ᾮ
        self.assertEqual(beta.convert("$*+I&"), "\u03AA")        # Ϊ
        self.assertEqual(beta.convert("$*+U&"), "\u03AB")        # Ϋ

    def test_capitals_with_post_diacritics(self):
        self.assertEqual(beta.convert("$*A)/&"), "\u1F0C")       # Ἄ
        self.assertEqual(beta.convert("$*W)=|&"), "\u1FAE")      # ᾮ
        self.assertEqual(beta.convert("$*I+&"), "\u03AA")        # Ϊ

    def test_non_canonical_diacritic_order_on_capital(self):
        # Accent before breathing should still NFC-compose to Ἅ
        self.assertEqual(beta.convert("$*/(A&"), "\u1F0D")

    def test_live_orestes_regression(self):
        result = beta.convert("$*)ORE/STHS&")
        self.assertEqual(result, "Ὀρέστης")
        self.assertTrue(unicodedata.is_normalized("NFC", result))

    def test_capital_lunate_sigma(self):
        self.assertEqual(beta.convert("$*S3W/KRATHS&"), "\u03F9ώκρατης")

    def test_dangling_asterisk_in_greek(self):
        self.assertEqual(beta.convert("$*&"), "*")
        self.assertEqual(beta.convert("$* &"), "* ")
        self.assertEqual(beta.convert("$*) &"), "*\u0313 ")


class TestBetaCodeSigmaAndNormalization(unittest.TestCase):
    def test_word_final_sigma_basic(self):
        self.assertEqual(beta.convert("$TURANNI/DOS&"), "τυραννίδος")
        self.assertEqual(beta.convert("$SOFO/S&"), "σοφός")

    def test_word_final_sigma_before_punctuation_and_latin(self):
        raw = '$LO/GOS, KAI\\ LO/GOS. LO/GOS; LO/GOS: W(S\' LO/GOS_ [0LO/GOS]0 "0LO/GOS"0&et'
        # Beta Code ';' maps to ';' (\u003B) and ':' maps to '·' (\u00B7)
        expected = "λόγος, καὶ λόγος. λόγος; λόγος· ὡς’ λόγος— [λόγος] “λόγος”et"
        self.assertEqual(beta.convert(raw), expected)

    def test_sigma_with_combining_dot_below(self):
        # Word-final sigma with underdot -> final sigma + combining dot below
        self.assertEqual(beta.convert("$LO/GOS? KAI/&"), "λόγος\u0323 καί")
        # Medial sigma with underdot before Greek letter -> medial sigma
        self.assertEqual(beta.convert("$S?W&"), "σ\u0323ω")

    def test_sigma_before_hyphen_stays_medial(self):
        # Word broken across lines with '-' (\u2010) keeps medial sigma
        self.assertEqual(beta.convert("$PROS-&"), "προσ\u2010")

    def test_sigma_inside_editorial_brackets(self):
        # Brackets inside a word are transparent to final-sigma look-ahead
        self.assertEqual(beta.convert("$[S]TRATHGO/S&"), "[σ]τρατηγός")
        self.assertEqual(beta.convert("$PRO[2S]2ELQEI=N&"), "προ\u27E8σ\u27E9ελθεῖν")
        # Word-final sigma inside closing bracket still becomes final sigma
        self.assertEqual(beta.convert("$A)NQRW/PO[S]&"), "ἀνθρώπο[ς]")
        self.assertEqual(beta.convert("$[0LO/GOS]0 KAI/&"), "[λόγος] καί")

    def test_explicit_sigma_variants(self):
        # S1: explicit medial sigma (must not be converted to final sigma)
        self.assertEqual(beta.convert("$PROS1 KAI/&"), "προσ καί")
        # S2: explicit final sigma (even mid-word)
        self.assertEqual(beta.convert("$LO/GOS2A&"), "λόγοςα")
        # S3: explicit lunate sigma
        self.assertEqual(beta.convert("$LO/GOS3&"), "λόγο\u03F2")

    def test_angle_brackets_and_nfc(self):
        result = beta.convert("[2text]2")
        self.assertEqual(result, "\u27E8text\u27E9")
        # Verify NFC does not turn them into CJK \u3008 / \u3009
        self.assertEqual(unicodedata.normalize("NFC", result), "\u27E8text\u27E9")
        self.assertNotIn("\u3008", result)
        self.assertNotIn("\u3009", result)

    def test_output_is_nfc_normalized(self):
        samples = [
            "$*)ORE/STHS KAI\\ TURANNI/DOS&",
            "$*(/A *)A| *)W=|&",
            "[2$LO/GOS&]2",
        ]
        for sample in samples:
            out = beta.convert(sample)
            self.assertTrue(unicodedata.is_normalized("NFC", out), f"Not NFC: {out!r}")

    def test_bracket_table_fixes(self):
        # [10 / ]10: Large square brackets (ESCAPE_RSQUARE[10] was previously '[')
        self.assertEqual(beta.convert("[10text]10"), "[text]")
        # [13 / ]13: Italic square brackets (previously leaked '$3[' and ']$')
        self.assertEqual(beta.convert("[13text]13"), "[text]")
        self.assertNotIn("$", beta.convert("[13text]13"))


if __name__ == "__main__":
    unittest.main()
