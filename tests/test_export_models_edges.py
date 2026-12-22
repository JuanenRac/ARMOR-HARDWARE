# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
"""The edges of the export of the enclosure models (tools/export_models.py), without OpenSCAD: a model file that is empty or was not written, the end of a long error text, a piece
asked for twice or together with an unknown one, a listing that asks for a folder, a folder that does not exist yet, and the script run as a program."""
from __future__ import annotations

import io
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import export_models  # noqa: E402


def run_main(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = export_models.main(argv)
    return code, out.getvalue(), err.getvalue()


def good_run(command, **_kwargs):
    Path(command[command.index("-o") + 1]).write_bytes(b"model")
    return subprocess.CompletedProcess(command, 0, "", "")


class CommandEdgeTests(unittest.TestCase):
    def test_a_piece_with_no_switch_has_only_the_output_and_the_source(self):
        piece = export_models.Piece("plain", "node_box.scad", ())
        command = export_models.command(piece, "3mf", Path("out"), "scad")
        self.assertEqual(command[0], "scad")
        self.assertEqual(len(command), 4)
        self.assertEqual(command[1], "-o")
        self.assertTrue(command[2].endswith("plain.3mf"))
        self.assertTrue(command[3].endswith("node_box.scad"))

    def test_a_switch_is_one_argument_for_the_name_and_one_for_the_value(self):
        piece = export_models.Piece("p", "node_box.scad", (("a", "1"), ("b", '"x y"')))
        command = export_models.command(piece, "stl", Path("out"))
        self.assertEqual(command[1:5], ["-D", "a=1", "-D", 'b="x y"'])

    def test_a_folder_with_a_space_stays_one_argument(self):
        piece = export_models.pieces()[0]
        command = export_models.command(piece, "stl", Path("my models"))
        self.assertEqual(command[command.index("-o") + 1], str(Path("my models") / f"{piece.name}.stl"))

    def test_the_format_is_matched_exactly(self):
        for wrong in ("", "STL", "stl ", ".stl", "3MF"):
            with self.assertRaises(ValueError, msg=repr(wrong)):
                export_models.command(export_models.pieces()[0], wrong, Path("out"))

    def test_the_refused_format_is_named_in_the_error(self):
        with self.assertRaises(ValueError) as caught:
            export_models.command(export_models.pieces()[0], "obj", Path("out"))
        self.assertIn("'obj'", str(caught.exception))

    def test_every_piece_has_a_distinct_name_made_of_safe_characters(self):
        names = [piece.name for piece in export_models.pieces()]
        self.assertEqual(len(set(names)), len(names))
        for name in names:
            self.assertRegex(name, r"^[a-z0-9_]+$")

    def test_every_source_a_piece_names_is_in_the_scad_folder(self):
        for piece in export_models.pieces():
            self.assertTrue((ROOT / "scad" / piece.source).is_file(), piece.name)


class ListEdgeTests(unittest.TestCase):
    def test_without_arguments_the_pieces_are_listed(self):
        code, out, _err = run_main([])
        self.assertEqual(code, 0)
        self.assertEqual(out.split(), [piece.name for piece in export_models.pieces()])

    def test_list_wins_over_a_folder_and_renders_nothing(self):
        with mock.patch.object(subprocess, "run") as run, tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "models"
            code, out, _err = run_main(["--list", "--out", str(target)])
            self.assertFalse(target.exists())
        self.assertEqual(code, 0)
        self.assertEqual(len(out.split()), len(export_models.pieces()))
        run.assert_not_called()

    def test_a_piece_asked_for_twice_is_listed_once(self):
        _code, out, _err = run_main(["--list", "--piece", "node_box_solar_lid", "--piece", "node_box_solar_lid"])
        self.assertEqual(out.split(), ["node_box_solar_lid"])

    def test_the_listing_keeps_the_order_of_the_pieces_and_not_that_of_the_request(self):
        _code, out, _err = run_main(["--list", "--piece", "node_box_alarm_lid", "--piece", "node_enclosure_radar_exploded"])
        self.assertEqual(out.split(), ["node_enclosure_radar_exploded", "node_box_alarm_lid"])

    def test_one_unknown_piece_among_good_ones_refuses_everything_and_names_it(self):
        with mock.patch.object(subprocess, "run") as run:
            code, out, err = run_main(["--piece", "node_box_solar_lid", "--piece", "ghost", "--piece", "another"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("another, ghost", err)
        run.assert_not_called()

    def test_a_piece_name_is_matched_whole_and_not_by_a_part(self):
        code, _out, err = run_main(["--piece", "node_box_solar"])
        self.assertEqual(code, 2)
        self.assertIn("node_box_solar", err)


class ExportEdgeTests(unittest.TestCase):
    def export(self, fake, argv_extra: list[str]):
        with mock.patch.object(export_models.shutil, "which", return_value="openscad"), mock.patch.object(subprocess, "run", side_effect=fake) as run, \
                tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "deep" / "models"
            code, out, err = run_main(["--out", str(target), *argv_extra])
            made = target.is_dir()
        return code, out, err, run, made

    def test_the_folder_is_made_when_it_does_not_exist(self):
        code, _out, _err, _run, made = self.export(good_run, ["--piece", "node_box_solar_box"])
        self.assertEqual(code, 0)
        self.assertTrue(made)

    def test_a_run_that_succeeds_but_writes_nothing_is_a_failure(self):
        def silent(command, **_kwargs):
            return subprocess.CompletedProcess(command, 0, "", "")
        code, out, err, _run, _made = self.export(silent, ["--piece", "node_box_solar_box"])
        self.assertEqual(code, 1)
        self.assertEqual(err.count("FAIL node_box_solar_box"), 2)
        self.assertIn("2 failed", out)

    def test_a_model_file_of_zero_bytes_is_a_failure_and_not_a_pass(self):
        def empty(command, **_kwargs):
            Path(command[command.index("-o") + 1]).write_bytes(b"")
            return subprocess.CompletedProcess(command, 0, "", "")
        code, out, _err, _run, _made = self.export(empty, ["--piece", "node_box_solar_lid"])
        self.assertEqual(code, 1)
        self.assertIn("EXPORT_MODELS=FAIL", out)
        self.assertNotIn("EXPORT_MODELS=PASS", out)

    def test_a_failed_run_does_not_stop_the_other_pieces(self):
        def bad_first(command, **_kwargs):
            if "node_box_solar_box.stl" in command[command.index("-o") + 1]:
                return subprocess.CompletedProcess(command, 1, "", "ERROR")
            return good_run(command)
        code, out, _err, run, _made = self.export(bad_first, ["--piece", "node_box_solar_box", "--piece", "node_box_solar_lid"])
        self.assertEqual(code, 1)
        self.assertEqual(run.call_count, 4)
        self.assertIn("ok node_box_solar_lid.3mf", out)
        self.assertIn("2 pieces, 2 formats, 1 failed", out)

    def test_only_the_last_300_characters_of_a_long_error_are_shown(self):
        message = "A" * 1000 + "THE-END"

        def bad(command, **_kwargs):
            return subprocess.CompletedProcess(command, 1, "", message + "\n\n")
        _code, _out, err, _run, _made = self.export(bad, ["--piece", "node_box_solar_box"])
        line = err.splitlines()[0]
        self.assertTrue(line.endswith("THE-END"))
        self.assertLessEqual(len(line.split(": ", 1)[1]), 300)

    def test_an_error_with_no_text_still_names_the_file(self):
        def bad(command, **_kwargs):
            return subprocess.CompletedProcess(command, 3, "", "")
        _code, _out, err, _run, _made = self.export(bad, ["--piece", "node_box_solar_box"])
        self.assertTrue(err.startswith("FAIL node_box_solar_box.stl:"))

    def test_a_run_that_hangs_fails_its_piece_and_the_others_are_still_exported(self):
        def hangs_first(command, **kwargs):
            if "node_box_solar_box.stl" in command[command.index("-o") + 1]:
                raise subprocess.TimeoutExpired(command, kwargs["timeout"])
            return good_run(command)
        code, out, err, run, _made = self.export(hangs_first, ["--piece", "node_box_solar_box", "--piece", "node_box_solar_lid"])
        self.assertEqual(code, 1)
        self.assertEqual(run.call_count, 4)
        self.assertIn("FAIL node_box_solar_box.stl: TimeoutExpired", err)
        self.assertIn("ok node_box_solar_lid.stl", out)
        self.assertIn("EXPORT_MODELS=FAIL 2 pieces, 2 formats, 1 failed", out)

    def test_a_program_that_cannot_be_started_fails_its_piece_and_does_not_end_in_a_traceback(self):
        def cannot_start(command, **_kwargs):
            raise PermissionError("not allowed")
        code, out, err, _run, _made = self.export(cannot_start, ["--piece", "node_box_solar_box"])
        self.assertEqual(code, 1)
        self.assertIn("PermissionError: not allowed", err)
        self.assertIn("2 failed", out)

    def test_the_size_of_each_model_file_is_printed(self):
        _code, out, _err, _run, _made = self.export(good_run, ["--piece", "node_box_solar_box"])
        self.assertIn("ok node_box_solar_box.stl (5 bytes)", out)

    def test_each_run_has_a_time_limit_and_is_not_checked_by_the_call(self):
        _code, _out, _err, run, _made = self.export(good_run, ["--piece", "node_box_solar_box"])
        for call in run.call_args_list:
            self.assertEqual(call.kwargs["timeout"], 600)
            self.assertIs(call.kwargs["check"], False)
            self.assertIs(call.kwargs["capture_output"], True)


class ScriptEntryTests(unittest.TestCase):
    def test_run_as_a_script_it_lists_the_pieces_and_exits_with_0(self):
        saved = sys.argv
        sys.argv = ["export_models.py", "--list"]
        out = io.StringIO()
        try:
            with redirect_stdout(out), self.assertRaises(SystemExit) as caught:
                runpy.run_path(str(TOOLS / "export_models.py"), run_name="__main__")
        finally:
            sys.argv = saved
        self.assertEqual(caught.exception.code, 0)
        self.assertEqual(len(out.getvalue().split()), len(export_models.pieces()))


if __name__ == "__main__":
    unittest.main()
