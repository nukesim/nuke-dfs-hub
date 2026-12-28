import unittest
from pathlib import Path
import sys
import tempfile
import shutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nuke_playoff_data import load_playoff_payload, render_playoff_html

ASSETS = Path(__file__).resolve().parents[1] / "assets"


class PlayoffDataTest(unittest.TestCase):
    def test_provided_data_and_script_safe_html(self):
        payload = load_playoff_payload(ASSETS)
        self.assertEqual(len(payload["players"]), 1448)
        self.assertEqual(len(payload["teams"]), 14)
        walker = next(p for p in payload["players"] if p["name"] == "Kenneth Walker III")
        self.assertEqual(walker["team"], "KC")
        html = render_playoff_html(ASSETS)
        self.assertNotIn("/*NUKE_PLAYOFF_DATA*/ null", html)
        self.assertIn('"firstName"', (ASSETS / "nfl_playoff_2026_adp.csv").read_text())
        self.assertIn("roster-aware", html.lower())

    def test_payload_cannot_close_its_script(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            for f in ASSETS.glob("nfl_playoff*"):
                shutil.copyfile(f, folder / f.name)
            csv = folder / "nfl_playoff_2026_adp.csv"
            csv.write_text(csv.read_text().replace('"Christian"', '"</script><script>bad</script>"', 1))
            html = render_playoff_html(folder)
            self.assertNotIn("</script><script>bad", html)
            self.assertIn("\\u003c/script>", html)


if __name__ == "__main__":
    unittest.main()
