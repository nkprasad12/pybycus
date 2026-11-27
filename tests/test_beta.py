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
    def test_line_scoped_alphabet_and_font_reset(self):
        dec = BetaCode()
        # Unclosed $ and &7 do NOT leak to the next line
        self.assertEqual(dec.convert("Cicero: $*)ORE/STHS"), "Cicero: Ὀρέστης")
        self.assertEqual(dec.convert("Postea Latinum."), "Postea Latinum.")
        # Explicit $ on next line continues Greek cleanly
        self.assertEqual(dec.convert("$KAI\\ TURANNI/DOS& finit."), "καὶ τυραννίδος finit.")
        # Unclosed &7 resets on next line
        self.assertEqual(
            dec.convert_spans("&7LEMMA"),
            [{"text": "LEMMA", "fonts": [7]}],
        )
        self.assertEqual(dec.convert_spans("plain next line"), "plain next line")

    def test_work_scoped_braces_and_quotes_persist_across_lines(self):
        dec = BetaCode()
        self.assertEqual(
            dec.convert_spans('{43"0ut de-'),
            [{"text": "“ut de\u2010", "scopes": [43]}],
        )
        self.assertEqual(dec.active_scopes, (43,))
        self.assertEqual(
            dec.convert_spans('generem"0}43 post'),
            [{"text": "generem”", "scopes": [43]}, " post"],
        )
        self.assertEqual(dec.active_scopes, ())

    def test_reset_restores_alphabet_scopes_and_quotes(self):
        dec = BetaCode()
        self.assertEqual(dec.convert('{43$LO/GOS "0open'), "λόγος “open")
        self.assertEqual(dec.active_scopes, (43,))
        dec.reset()
        self.assertEqual(dec.active_scopes, ())
        self.assertEqual(dec.convert_spans('"0Salve"0'), "“Salve”")

    def test_reset_with_explicit_alphabet(self):
        dec = BetaCode()
        dec.reset(alphabet="g")
        self.assertEqual(dec.convert("LO/GOS"), "λόγος")

    def test_reset_quotes_preserves_scopes_and_default_alphabet(self):
        dec = BetaCode(default="g")
        self.assertEqual(dec.convert('{1LO/GOS "0'), "λόγος “")
        dec.reset_quotes()
        self.assertEqual(
            dec.convert_spans('"0LO/GOS"0}1'),
            [{"text": "“λόγος”", "scopes": [1]}],
        )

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
        self.assertEqual(d1.convert('{43$"0LO/GOS'), "“λόγος")
        # d2 must still have no active scopes and opening quote state
        self.assertEqual(d2.convert_spans('"0Salve"0'), "“Salve”")
        # d1 keeps {43} scope and closing quote state (while alphabet resets to Latin)
        self.assertEqual(
            d1.convert_spans('$KAI/"0}43'),
            [{"text": "καί”", "scopes": [43]}],
        )

    def test_multiple_quote_styles_independent(self):
        dec = BetaCode()
        self.assertEqual(
            dec.convert('"0a "3b "6c d"0 e"3 f"6'),
            "“a ‘b «c d” e’ f»",
        )

    def test_smart_quotes_context_disambiguation(self):
        dec = BetaCode()
        # Unclosed quote inside fragment (Festus 153.65) must NOT invert next quote
        self.assertEqual(dec.convert('[2"Neque fidem]2'), "\u27E8\u201cNeque fidem\u27E9")
        self.assertEqual(dec.convert('. . . "decuit'), ". . . \u201cdecuit")
        # Closing quote with missing opener (Servius 2.54.2) stays closing
        self.assertEqual(dec.convert('sequuntur".'), "sequuntur\u201d.")
        # Lucilius dash + bracket + single quote before opening double quote
        self.assertEqual(dec.convert('_"[2a]2t nego"'), "\u2014\u201c\u27E8a\u27E9t nego\u201d")
        self.assertEqual(dec.convert('\'"crus lapide"'), "'\u201ccrus lapide\u201d")
        self.assertGreater(dec.quote_stats["contextVsToggleDisagreements"], 0)

    def test_line_scoped_false_preserves_multiline_greek(self):
        dec = BetaCode(line_scoped=False)
        self.assertEqual(dec.convert("Cicero: $*)ORE/STHS"), "Cicero: Ὀρέστης")
        self.assertEqual(dec.convert("KAI\\ TURANNI/DOS& finit."), "καὶ τυραννίδος finit.")
        self.assertEqual(dec.convert("Postea Latinum."), "Postea Latinum.")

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


class TestStage2EscapesAndSpans(unittest.TestCase):
    def test_percent_escapes_all(self):
        self.assertEqual(beta.convert("%a %0b", strict=True), "\u2020a \u2020b")
        self.assertEqual(
            beta.convert("v%1e%1t%1e%1re%1 @%1", strict=True),
            unicodedata.normalize("NFC", "v\u0323e\u0323t\u0323e\u0323re\u0323 \u00B7"),
        )
        self.assertEqual(beta.convert("%3", strict=True), "/")
        self.assertEqual(beta.convert("1%19`2", strict=True), "1\u20132")
        self.assertEqual(
            beta.convert("su%27it modo su%26it", strict=True),
            unicodedata.normalize("NFC", "su\u0306it modo su\u0304it"),
        )
        self.assertEqual(
            beta.convert("habere @%26 @%27 @%26 ; ", strict=True),
            "habere \u00AF \u02D8 \u00AF ; ",
        )
        self.assertEqual(
            beta.convert("%40%41%42%45%46%145%146%150%160", strict=True),
            "\u23D1\u2013\u23D5\u23D3\u23D4\u2013\u0301\u00B7|\u2212",
        )
        self.assertEqual(
            beta.convert("%ce%149lo", strict=True),
            unicodedata.normalize("NFC", "\u2020ce\u0328lo"),
        )

    def test_hash_escapes_all(self):
        expected = {
            "#2": "\u03DB",
            "#150": "\u221E",
            "#209": "\u263E",
            "#1100": "\u2183",
            "#1105": unicodedata.normalize("NFC", "M\u030A"),
            "#1107": "S\u0336S\u0336",
            "#1108": "X\u0336",
            "#1109": "=",
            "#1110": "\u2013",
            "#1119": "\u0110",
            "#1123": "\u0142",
            "#1125": "\u25D0",
            "#1126": "\u25CB",
            "#1127": "V\u0336",
            "#1128": "I\u0336I\u0336S\u0336",
            "#1129": "Z\u0336",
            "#1130": "\\",
            "#1131": "\\\\",
            "#1132": "\\\u0336",
            "#1133": "\u2108",
            "#1134": "Q\u0336",
            "#1135": "\uA76E",
            "#1136": "\u2112",
        }
        for code, glyph in expected.items():
            self.assertEqual(beta.convert(code, strict=True), glyph, f"Failed for {code}")

    def test_latin_diacritics_and_backticks(self):
        self.assertEqual(
            beta.convert("Vt illu/m pri/mus V/t St/", strict=True),
            unicodedata.normalize("NFC", "Vt illu\u0301m pri\u0301mus V\u0301t St\u0301"),
        )
        self.assertEqual(
            beta.convert("de%1/mu%1t%1a%1ssis", strict=True),
            unicodedata.normalize("NFC", "de\u0323\u0301mu\u0323t\u0323a\u0323ssis"),
        )
        self.assertEqual(beta.convert("aut acutus est @/ aut circumflexus @= .", strict=True), "aut acutus est \u00B4 aut circumflexus \u02C6 .")
        self.assertEqual(beta.convert("est @/Orcho", strict=True), "est \u00B4Orcho")
        self.assertEqual(beta.convert("gravis accentus @\\", strict=True), "gravis accentus `")
        self.assertEqual(beta.convert("poe+tam Ku+bler Mu+ller", strict=True), "poëtam Kübler Müller")
        self.assertEqual(beta.convert("a+b + 1+2", strict=True), "äb + 1+2")
        self.assertEqual(beta.convert("spe=s Ro=ma", strict=True), "spês Rôma")
        self.assertEqual(beta.convert("%%146s=%146", strict=True), "\u2020\u00B7s=\u00B7")
        self.assertEqual(beta.convert("Se/ne\\que", strict=True), "Sénèque")
        self.assertEqual(beta.convert("@@@@@`1908", strict=True), "1908")

    def test_convert_spans_fast_path_and_nesting(self):
        dec = BetaCode()
        # Fast path returns plain str
        res = dec.convert_spans("@@Salve, munde! @8", strict=True)
        self.assertIsInstance(res, str)
        self.assertEqual(res, "Salve, munde! ")

        # Nested {43} + &7 + Greek clearing Latin font + overline
        res2 = dec.convert_spans(
            "{43&7LEMMA& $LO/GOS& <30&7cccc&>30}43 post", strict=True
        )
        self.assertEqual(
            res2,
            [
                {"text": "LEMMA", "scopes": [43], "fonts": [7]},
                {"text": " λόγος ", "scopes": [43]},
                {"text": "cccc", "scopes": [43], "fonts": [7, "overline"]},
                " post",
            ],
        )

    def test_combining_mark_attaches_to_previous_span(self):
        dec = BetaCode()
        # Combining ogonek after & transition stays attached to 'e'
        res = dec.convert_spans("&7Lace&%149&7demon.&", strict=True)
        self.assertEqual(
            res,
            [{"text": unicodedata.normalize("NFC", "Lace\u0328demon."), "fonts": [7]}],
        )
        res2 = dec.convert_spans("Lace&%149&7demon.&", strict=True)
        self.assertEqual(
            res2,
            [unicodedata.normalize("NFC", "Lace\u0328"), {"text": "demon.", "fonts": [7]}],
        )

    def test_strict_mode_rejects_unknown_escapes(self):
        bad_inputs = [
            "%99",
            "#999",
            "{2",
            "}2",
            "}43",  # unmatched close
            "[1",
            "]1",
            "[10",
            "<5",
            ">5",
            "<0unclosed",  # unclosed overline at EOL
            ">0",   # unmatched overline close
            "&2",
            "$1",
            "@2",
            '"99',
            "^4",
        ]
        for bad in bad_inputs:
            dec = BetaCode()
            with self.assertRaises(ValueError, msg=f"Expected ValueError for {bad!r}"):
                dec.convert_spans(bad, strict=True)


if __name__ == "__main__":
    unittest.main()
