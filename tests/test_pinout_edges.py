# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
"""The edges of the pin table (tools/pinout.py) on small stand-in headers, so none of these tests needs another repository: the exact limits of the pins, conditions that are
refused, text that ends in a line break or has the line endings of Windows, a header that lacks a table, and the cells and rows of the document."""
from __future__ import annotations

import runpy
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import pinout  # noqa: E402

RULES = (
    "constexpr PinInfo pin_info(int gpio) {\n"
    '  if (gpio == 0) return {gpio, PinUse::kCaution, Reserved::kNone, "boot", true};\n'
    '  if (gpio >= 8 && gpio <= 9 && kHasEthernet) return {gpio, PinUse::kReserved, Reserved::kEthernet, "", false};\n'
    '  if (gpio >= 8 && gpio <= 10) return {gpio, PinUse::kCaution, Reserved::kNone, "strapping", true};\n'
    '  if (gpio == 48) return {gpio, PinUse::kCaution, Reserved::kNone, "led", true};\n'
    "  return {gpio, PinUse::kFree, Reserved::kNone, \"\", true};\n"
    "}\n"
)


class SectionEdgeTests(unittest.TestCase):
    def test_an_empty_text_has_no_lines_for_either_board(self):
        self.assertEqual(pinout.sections(""), ([], []))

    def test_a_final_line_break_adds_no_empty_line(self):
        eth, wifi = pinout.sections("a\nb\n")
        self.assertEqual((eth, wifi), (["a", "b"], ["a", "b"]))

    def test_line_endings_of_windows_split_the_same_way(self):
        eth, wifi = pinout.sections("a\r\n#if defined(ARMOR_BOARD_S3_ETH)\r\nb\r\n#else\r\nc\r\n#endif\r\nd\r\n")
        self.assertEqual((eth, wifi), (["a", "b", "d"], ["a", "c", "d"]))

    def test_an_else_or_an_endif_outside_a_block_is_an_ordinary_line(self):
        eth, wifi = pinout.sections("#else\n#endif\nx")
        self.assertEqual(eth, ["#else", "#endif", "x"])
        self.assertEqual(wifi, eth)

    def test_a_block_that_is_never_closed_keeps_the_rest_for_the_ethernet_board_only(self):
        eth, wifi = pinout.sections("#if defined(ARMOR_BOARD_S3_ETH)\nb\nc")
        self.assertEqual((eth, wifi), (["b", "c"], []))

    def test_indented_directives_are_still_directives(self):
        eth, wifi = pinout.sections("   #if defined(ARMOR_BOARD_S3_ETH)\nb\n\t#else\nc\n  #endif")
        self.assertEqual((eth, wifi), (["b"], ["c"]))


class ConditionEdgeTests(unittest.TestCase):
    def test_the_first_and_the_last_gpio_are_the_limits_of_the_range(self):
        self.assertTrue(pinout.condition("gpio >= kFirstGpio && gpio <= kLastGpio", 0, True))
        self.assertTrue(pinout.condition("gpio >= kFirstGpio && gpio <= kLastGpio", 48, True))
        self.assertFalse(pinout.condition("gpio >= kFirstGpio && gpio <= kLastGpio", 49, True))
        self.assertFalse(pinout.condition("gpio >= kFirstGpio && gpio <= kLastGpio", -1, True))

    def test_a_comparison_is_exact_at_its_limit(self):
        self.assertTrue(pinout.condition("gpio >= 26", 26, True))
        self.assertFalse(pinout.condition("gpio >= 26", 25, True))
        self.assertTrue(pinout.condition("gpio <= 32", 32, True))
        self.assertFalse(pinout.condition("gpio <= 32", 33, True))
        self.assertFalse(pinout.condition("gpio < 26", 26, True))
        self.assertFalse(pinout.condition("gpio > 32", 32, True))

    def test_not_equal_is_read_and_is_not_taken_for_a_negation(self):
        self.assertTrue(pinout.condition("gpio != 5", 6, True))
        self.assertFalse(pinout.condition("gpio != 5", 5, True))
        self.assertTrue(pinout.condition("gpio != 5 && !kHasEthernet", 6, False))

    def test_a_stray_exclamation_mark_is_still_refused(self):
        with self.assertRaises((ValueError, SyntaxError)):
            pinout.condition("gpio !", 1, True)

    def test_the_words_true_and_false_and_a_negation_of_them(self):
        self.assertTrue(pinout.condition("true", 0, True))
        self.assertFalse(pinout.condition("false", 0, True))
        self.assertTrue(pinout.condition("!false", 0, True))
        self.assertFalse(pinout.condition("!kHasEthernet", 0, True))
        self.assertTrue(pinout.condition("!kHasEthernet", 0, False))

    def test_the_answer_is_a_real_boolean_even_when_the_expression_is_a_number(self):
        for expression, expected in (("gpio", False), ("gpio + 1", True)):
            answer = pinout.condition(expression, 0, True)
            self.assertIs(answer, expected, expression)

    def test_parentheses_group_an_or_inside_an_and(self):
        expression = "(gpio == 1 || gpio == 3) && kHasEthernet"
        self.assertTrue(pinout.condition(expression, 3, True))
        self.assertFalse(pinout.condition(expression, 2, True))
        self.assertFalse(pinout.condition(expression, 3, False))

    def test_text_that_is_not_a_comparison_of_numbers_is_refused(self):
        for hostile in ("gpio; 1", "gpio.real", "'a'", "gpio == 1 # x", "gpio ** 2", "gpio // 2", "gpio, 1"):
            with self.assertRaises(ValueError, msg=hostile):
                pinout.condition(hostile, 1, True)

    def test_an_unknown_name_and_a_broken_expression_do_not_pass_silently(self):
        with self.assertRaises(NameError):
            pinout.condition("kUnknown", 1, True)
        for broken in ("", "gpio &&", "&& gpio", "(gpio", "gpio\nand 1"):
            with self.assertRaises(SyntaxError, msg=broken):
                pinout.condition(broken, 1, True)

class ClassifyEdgeTests(unittest.TestCase):
    def setUp(self):
        self.classes = pinout.classify(RULES)

    def test_every_gpio_of_the_range_is_classified_on_both_boards_including_the_two_limits(self):
        for board in pinout.BOARDS:
            self.assertEqual(sorted(self.classes[board]), list(range(0, 49)))

    def test_the_first_rule_that_matches_wins(self):
        self.assertEqual(self.classes["s3-eth"][8][:3], ("kReserved", "kEthernet", ""))
        self.assertEqual(self.classes["s3-eth"][10][:3], ("kCaution", "kNone", "strapping"))
        self.assertEqual(self.classes["s3-wifi"][8][:3], ("kCaution", "kNone", "strapping"))

    def test_a_rule_is_exact_at_both_ends_of_its_range(self):
        eth = self.classes["s3-eth"]
        self.assertEqual(eth[7][0], "kFree")
        self.assertEqual(eth[8][0], "kReserved")
        self.assertEqual(eth[9][0], "kReserved")
        self.assertEqual(eth[10][0], "kCaution")
        self.assertEqual(eth[11][0], "kFree")

    def test_the_pin_that_no_rule_names_is_free_and_on_the_header(self):
        self.assertEqual(self.classes["s3-eth"][20], ("kFree", "kNone", "", True))

    def test_the_last_pin_is_read_and_the_first_is_read(self):
        self.assertEqual(self.classes["s3-eth"][0][2], "boot")
        self.assertEqual(self.classes["s3-wifi"][48][2], "led")

    def test_the_header_flag_follows_the_rule(self):
        self.assertFalse(self.classes["s3-eth"][8][3])
        self.assertTrue(self.classes["s3-eth"][10][3])

    def test_a_header_without_the_pin_table_is_refused(self):
        with self.assertRaises(ValueError):
            pinout.classify("nothing here\n")



PORTS = (
    "#if defined(ARMOR_BOARD_S3_ETH)\n"
    "constexpr std::array<DefaultPins, kPortCount> kDefaultPins = {{\n"
    "    {1, 2, -1},\n"
    "    {3, 4, 5},\n"
    "}};\n"
    "#else\n"
    "constexpr std::array<DefaultPins, kPortCount> kDefaultPins = {{\n"
    "    {6, 7, 8},\n"
    "}};\n"
    "#endif\n"
)


class DefaultPortEdgeTests(unittest.TestCase):
    def test_the_rows_of_each_board_are_read_and_minus_one_is_kept(self):
        found = pinout.default_ports(PORTS)
        self.assertEqual(found["s3-eth"], [(1, 2, -1), (3, 4, 5)])
        self.assertEqual(found["s3-wifi"], [(6, 7, 8)])

    def test_the_line_endings_of_windows_give_the_same_rows(self):
        self.assertEqual(pinout.default_ports(PORTS.replace("\n", "\r\n")), pinout.default_ports(PORTS))

    def test_a_header_without_the_port_table_is_refused(self):
        with self.assertRaises(ValueError):
            pinout.default_ports("#if defined(ARMOR_BOARD_S3_ETH)\n#endif\n")


class BaseBoardEdgeTests(unittest.TestCase):
    def text(self, zigbee: str = "kZigbeePins{1, 2, -1, -1}", relays: str = "kRelayPins{1, 2, 3}", analog: str = "kAnalogPins{4, 5}") -> str:
        return ("#if defined(ARMOR_BOARD_S3_ETH)\n" + f"{zigbee};\n{relays};\n{analog};\n" + "#else\n" + "kZigbeePins{9, 9, 9, 9};\nkRelayPins{9};\nkAnalogPins{9};\n" + "#endif\n")

    def test_the_three_lists_are_read_for_each_board_and_minus_one_is_kept(self):
        found = pinout.base_board(self.text())
        self.assertEqual(found["s3-eth"], {"zigbee": [1, 2, -1, -1], "relays": [1, 2, 3], "analog": [4, 5]})
        self.assertEqual(found["s3-wifi"]["analog"], [9])

    def test_a_list_that_is_missing_names_itself_in_the_error(self):
        for name in ("kZigbeePins", "kRelayPins"):
            broken = self.text().replace(name, "kOther", 1)
            with self.assertRaises(ValueError) as caught:
                pinout.base_board(broken)
            self.assertIn(name, str(caught.exception))

    def test_without_the_analog_list_the_block_cannot_be_found(self):
        with self.assertRaises(ValueError):
            pinout.base_board(self.text().replace("kAnalogPins", "kNothing"))

    def test_a_list_with_a_word_that_is_not_a_number_is_refused(self):
        with self.assertRaises(ValueError):
            pinout.base_board(self.text(relays="kRelayPins{1, x, 3}"))

    def test_a_list_with_a_trailing_comma_is_refused_and_not_guessed(self):
        with self.assertRaises(ValueError):
            pinout.base_board(self.text(relays="kRelayPins{1, 2, }"))


class CellEdgeTests(unittest.TestCase):
    def test_a_free_pin_is_just_free(self):
        self.assertEqual(pinout.cell(("kFree", "kNone", "", True)), "free")

    def test_a_reserved_pin_gives_its_reason_and_ignores_the_note(self):
        self.assertEqual(pinout.cell(("kReserved", "kFlash", "boot", True)), "never: external flash")

    def test_a_reserved_pin_with_a_reason_the_table_does_not_know_is_just_never(self):
        self.assertEqual(pinout.cell(("kReserved", "kSomethingNew", "", True)), "never")

    def test_a_caution_pin_gives_its_note_and_ignores_the_reason(self):
        self.assertEqual(pinout.cell(("kCaution", "kFlash", "strapping", True)), "care: strapping pin, read at reset")

    def test_a_note_the_table_does_not_know_is_left_out(self):
        self.assertEqual(pinout.cell(("kCaution", "kNone", "mystery", True)), "care")

    def test_a_pin_that_is_not_on_the_header_says_so_after_the_words(self):
        self.assertEqual(pinout.cell(("kFree", "kNone", "", False)), "free (not on the header)")
        self.assertEqual(pinout.cell(("kReserved", "kPsram", "", False)), "never: octal PSRAM (not on the header)")

    def test_a_kind_of_use_the_table_does_not_know_is_an_error_and_not_a_blank(self):
        with self.assertRaises(KeyError):
            pinout.cell(("kOther", "kNone", "", True))


def uniform(use: str = "kFree") -> dict[str, dict[int, tuple[str, str, str, bool]]]:
    return {board: {gpio: (use, "kNone", "", True) for gpio in range(0, 49)} for board in pinout.BOARDS}


class RowEdgeTests(unittest.TestCase):
    def test_all_pins_equal_on_both_boards_are_one_row_from_the_first_to_the_last(self):
        rows = pinout.pin_rows(uniform())
        self.assertEqual(rows, [("0-48", "free", "free")])

    def test_a_single_pin_has_its_number_and_not_a_range(self):
        classes = uniform()
        classes["s3-eth"][0] = ("kCaution", "kNone", "boot", True)
        classes["s3-wifi"][0] = ("kCaution", "kNone", "boot", True)
        rows = pinout.pin_rows(classes)
        self.assertEqual(rows[0], ("0", "care: BOOT button, read at reset", "care: BOOT button, read at reset"))
        self.assertEqual(rows[1][0], "1-48")

    def test_the_last_pin_alone_closes_the_table(self):
        classes = uniform()
        classes["s3-eth"][48] = ("kCaution", "kNone", "led", True)
        rows = pinout.pin_rows(classes)
        self.assertEqual([row[0] for row in rows], ["0-47", "48"])

    def test_two_pins_that_agree_on_one_board_but_not_on_the_other_are_two_rows(self):
        classes = uniform()
        classes["s3-wifi"][5] = ("kReserved", "kFlash", "", True)
        rows = pinout.pin_rows(classes)
        self.assertEqual([row[0] for row in rows], ["0-4", "5", "6-48"])

    def test_the_rows_cover_every_pin_once_and_in_order(self):
        classes = pinout.classify(RULES)
        covered: list[int] = []
        for label, _eth, _wifi in pinout.pin_rows(classes):
            first, _, last = label.partition("-")
            covered += list(range(int(first), int(last or first) + 1))
        self.assertEqual(covered, list(range(0, 49)))


class RenderEdgeTests(unittest.TestCase):
    BASE = ("#if defined(ARMOR_BOARD_S3_ETH)\nkZigbeePins{1, 2, -1, -1};\nkRelayPins{3, 4};\nkAnalogPins{5, -1};\n#else\n"
            "kZigbeePins{1, 2, 3, 4};\nkRelayPins{3, 4};\nkAnalogPins{5, 6};\n#endif\n")

    def board(self) -> str:
        return (
            RULES
            + "#if defined(ARMOR_BOARD_S3_ETH)\nconstexpr std::array<DefaultPins, kPortCount> kDefaultPins = {{\n    {1, 2, -1},\n}};\n"
            + "#else\nconstexpr std::array<DefaultPins, kPortCount> kDefaultPins = {{\n    {6, 7, 8},\n}};\n#endif\n"
        )

    def test_the_document_ends_with_one_line_break_and_has_no_windows_line_endings(self):
        text = pinout.render(self.board(), self.BASE)
        self.assertTrue(text.endswith("\n"))
        self.assertFalse(text.endswith("\n\n"))
        self.assertNotIn("\r", text)

    def test_a_port_without_a_direction_pin_and_a_base_pin_not_chosen_show_a_dash(self):
        text = pinout.render(self.board(), self.BASE)
        self.assertIn("| 1 | 1 / 2 / - | 6 / 7 / 8 |", text)
        self.assertIn("| Analog input 2 (ADC1) | - | 6 |", text)
        self.assertIn("| Zigbee radio: rx, tx, reset, bootloader | 1, 2, -, - | 1, 2, 3, 4 |", text)

    def test_the_first_and_last_gpio_are_in_the_table(self):
        text = pinout.render(self.board(), self.BASE)
        self.assertIn("| 0 |", text)
        self.assertIn("| 48 |", text)

    def test_the_same_inputs_give_the_same_document(self):
        self.assertEqual(pinout.render(self.board(), self.BASE), pinout.render(self.board(), self.BASE))


class ScriptEntryTests(unittest.TestCase):
    def test_run_as_a_script_without_arguments_exits_with_2(self):
        saved = sys.argv
        sys.argv = ["pinout.py"]
        try:
            with self.assertRaises(SystemExit) as caught:
                runpy.run_path(str(TOOLS / "pinout.py"), run_name="__main__")
        finally:
            sys.argv = saved
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
