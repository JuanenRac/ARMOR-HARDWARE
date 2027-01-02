"""The two licences of this repository are said the same way everywhere: the designs are CERN-OHL-S-2.0, the code is GPL-3.0-or-later."""
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE-GPL
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGUAGES = ("", "_spa", "_fra", "_ita", "_deu", "_zho", "_jpn", "_por")


class Licences(unittest.TestCase):
    def test_both_licence_texts_are_in_the_repository(self):
        self.assertIn("SPDX-License-Identifier: CERN-OHL-S-2.0", (ROOT / "LICENSE").read_text(encoding="utf-8"))
        self.assertIn("GNU GENERAL PUBLIC LICENSE", (ROOT / "LICENSE-GPL").read_text(encoding="utf-8"))

    def test_every_design_source_names_the_hardware_licence(self):
        sources = sorted((ROOT / "scad").glob("*.scad"))
        self.assertTrue(sources)
        for source in sources:
            self.assertIn("SPDX-License-Identifier: CERN-OHL-S-2.0", source.read_text(encoding="utf-8")[:200], source.name)

    def test_the_manifest_and_the_readmes_say_the_same(self):
        manifest = json.loads((ROOT / "armor.project.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["licenses"], {"hardware_designs": "CERN-OHL-S-2.0", "code": "GPL-3.0-or-later"})
        for language in LANGUAGES:
            readme = (ROOT / f"README{language}.md").read_text(encoding="utf-8")
            self.assertIn("(LICENSE-GPL)", readme, language)
            self.assertIn("CERN-OHL-S-2.0", readme, language)


if __name__ == "__main__":
    unittest.main()
