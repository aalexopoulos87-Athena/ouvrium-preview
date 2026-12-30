
#!/usr/bin/env python3
"""Fixture tests for the third-party images gate and the combined launch gate.
Usage: python3 tools/test_thirdparty_images_gate.py"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent

class ThirdPartyImagesGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.write("assets/placeholder-art.json", json.dumps({"assets": {}}))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, content):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    def run_gate(self, script="thirdparty_images_gate.py"):
        return subprocess.run([sys.executable, str(HERE / script), str(self.root)],
                              capture_output=True, text=True,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))

    def assert_blocked(self, location, host, count=1):
        p = self.run_gate()
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn(f"FAIL {location} host={host} count={count}", p.stdout)
        return p

    def test_local_fixture_passes(self):
        self.write("index.html", """<html><head>
<link rel="stylesheet" href="assets/style.css">
<script src="assets/app.js"></script></head><body>
<a href="https://example.org/about">About</a>
<a href="https://example.org/linked-photo.png">Photo page</a>
<img src="assets/card.webp" srcset="assets/card.webp 1x, /assets/card-2x.webp 2x">
<img src="data:image/png;base64,AAAA">
<picture><source srcset="../assets/card.webp"><video poster="assets/poster.jpg"><source src="assets/loop.webm"></video></picture>
<svg xmlns="http://www.w3.org/2000/svg"><use href="#x"></use></svg>
</body></html>""")
        self.write("assets/style.css", '.a{background:url("assets/bg.png")} .b{background:url(#mask)}')
        self.write("assets/app.js", 'const card = "assets/card.webp"; const page = "https://example.org/faq";')
        self.write("assets/data.json", json.dumps({"hosts": ["local:"], "image": "assets/card.webp"}))
        p = self.run_gate()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("PASS", p.stdout)
        self.assertEqual(self.run_gate("launch_gate.py").returncode, 0)

    def test_third_party_img(self):
        self.write("index.html", '<html>\n<img src="https://cdn.example.net/card.webp">\n'
                                 '<img src="https://cdn.example.net/a.webp"><img srcset="local.webp 1x, //cdn.example.net/b.webp 2x">\n</html>')
        self.assert_blocked("index.html:2", "cdn.example.net", 1)
        self.assert_blocked("index.html:3", "cdn.example.net", 2)

    def test_css_url(self):
        self.write("assets/style.css", ".a{}\n.b{background-image:url('https://css.example.net/bg.png')}\n")
        self.assert_blocked("assets/style.css:2", "css.example.net")

    def test_js_url(self):
        self.write("assets/app.js", "\nconst base = 'https://js.example.net/cards/';\nimg.src = base + id;\n")
        self.write("index.html", '<script src="assets/app.js"></script>')
        p = self.assert_blocked("assets/app.js:2", "js.example.net")
        self.assertIn("PAGE index.html: js.example.net", p.stdout)

    def test_posters_sources_and_data(self):
        self.write("index.html", '<video poster="http://poster.example.net/p"></video>\n'
                                 '<picture><source srcset="//source.example.net/image"></picture>\n'
                                 '<div style="background:url(https://inline.example.net/x)"></div>\n')
        self.write("assets/data.json", json.dumps({
            "hosts": ["https://hosts.example.net/"],
            "cards": [{"image": "https://data.example.net/render?id=1"}],
        }).replace("/", "\\/"))
        self.assert_blocked("index.html:1", "poster.example.net")
        self.assert_blocked("index.html:2", "source.example.net")
        self.assert_blocked("index.html:3", "inline.example.net")
        self.assert_blocked("assets/data.json:1", "hosts.example.net")
        self.assert_blocked("assets/data.json:1", "data.example.net")

    def test_combined_gate_runs_both(self):
        self.write("assets/placeholder-art.json", json.dumps(
            {"assets": {"assets/ph.png": {"placeholder_art": True, "reason": "test"}}}))
        self.write("index.html", '<img src="assets/ph.png"><img src="https://cdn.example.net/a">')
        p = self.run_gate("launch_gate.py")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("placeholder_art_gate.py", p.stdout.splitlines()[-1])
        self.assertIn("thirdparty_images_gate.py", p.stdout.splitlines()[-1])

if __name__ == "__main__":
    unittest.main()
