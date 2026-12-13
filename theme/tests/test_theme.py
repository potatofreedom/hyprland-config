import colorsys
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import theme  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
NAMES = ["forest", "japan", "mono", "dark", "light"]


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


def palettes():
    out = {n: load(n) for n in NAMES}
    out["default"] = json.loads((ROOT / "default-palette.json").read_text())
    return out


def hls(color):
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return h * 360, l, s


def hue_in(h, lo, hi):
    return lo <= h <= hi if lo <= hi else (h >= lo or h <= hi)


class Derive(unittest.TestCase):
    def test_contrast_floors(self):
        for name, pal in palettes().items():
            t = theme.derive(pal)
            with self.subTest(name):
                self.assertGreaterEqual(theme.contrast(t["fg"], t["bg"]), 7)
                self.assertGreaterEqual(theme.contrast(t["accent"], t["bg"]), 4.5)
                self.assertGreaterEqual(theme.contrast(t["on_accent"], t["accent"]), 4.5)

    def test_bg_is_dark(self):
        for name, pal in palettes().items():
            t = theme.derive(pal)
            with self.subTest(name):
                # contrast against black below 1.6 means relative luminance below 0.03
                self.assertLess(theme.contrast(t["bg"], "#000000"), 1.6)

    def test_forest_roles(self):
        t = theme.derive(load("forest"))
        self.assertTrue(hue_in(hls(t["accent"])[0], 25, 50), t["accent"])
        self.assertTrue(hue_in(hls(t["accent2"])[0], 170, 200), t["accent2"])

    def test_japan_roles(self):
        t = theme.derive(load("japan"))
        h, _, s = hls(t["accent"])
        self.assertTrue(hue_in(h, 345, 15), t["accent"])
        self.assertGreaterEqual(s, 0.7)
        self.assertLessEqual(hls(t["accent2"])[2], 0.25)

    def test_mono_has_usable_accent(self):
        t = theme.derive(load("mono"))
        self.assertGreaterEqual(theme.contrast(t["accent"], t["bg"]), 4.5)

    def test_ansi_semantic(self):
        for name, pal in palettes().items():
            t = theme.derive(pal)
            with self.subTest(name):
                self.assertTrue(hue_in(hls(t["ansi1"])[0], 340, 20), t["ansi1"])
                self.assertTrue(hue_in(hls(t["ansi2"])[0], 80, 160), t["ansi2"])
                self.assertTrue(hue_in(hls(t["ansi4"])[0], 190, 260), t["ansi4"])

    def test_neon_zero_and_scale(self):
        pal = load("forest")
        calm, loud = theme.derive(pal, neon=0), theme.derive(pal, neon=1)
        self.assertGreaterEqual(hls(loud["ansi1"])[2], hls(calm["ansi1"])[2])

    def test_all_tokens_are_hex(self):
        t = theme.derive(load("forest"))
        names = ["bg", "surface", "surface2", "fg", "muted", "accent", "accent2",
                 "on_accent", "red", "green", "yellow", "glow"] + [f"ansi{i}" for i in range(16)]
        for n in names:
            with self.subTest(n):
                self.assertRegex(t[n], r"^#[0-9a-f]{6}$")


class BrightBlack(unittest.TestCase):
    def test_bright_black_is_readable(self):
        # fish autosuggestions and comments are drawn in this colour
        blue_tinted = dict(load("dark"), background="#0c0c30")
        for name, palette in {**palettes(), "blue": blue_tinted}.items():
            with self.subTest(name):
                t = theme.derive(palette)
                self.assertGreaterEqual(theme.contrast(t["ansi8"], t["bg"]), 3.0)


class Render(unittest.TestCase):
    TOKENS = {"accent": "#f2a53c", "path": "/a b/обои.jpg"}

    def test_render_filters(self):
        r = lambda s: theme.render(s, self.TOKENS)
        self.assertEqual(r("x {{accent}} y"), "x #f2a53c y")
        self.assertEqual(r("{{accent|strip}}"), "f2a53c")
        self.assertEqual(r("{{accent|rgb}}"), "242, 165, 60")
        self.assertEqual(r("{{accent|alpha:0.5}}"), "rgba(242, 165, 60, 0.5)")
        self.assertEqual(r("{{ path }}"), "/a b/обои.jpg")

    def test_render_unknown_raises(self):
        with self.assertRaises(KeyError):
            theme.render("{{nope}}", self.TOKENS)


class Apply(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.cache = self.home / ".cache" / "theme"
        self.cache.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def run_apply(self, *args, targets=None, path=None):
        env = dict(os.environ, HOME=str(self.home))
        if path is not None:
            env["PATH"] = str(path)
        if targets is not None:
            env["THEME_TARGETS"] = str(targets)
        return subprocess.run([sys.executable, str(ROOT / "theme.py"), "apply", "--no-reload", *args],
                              env=env, capture_output=True, text=True)

    def dests(self):
        cfg = tomllib.loads((ROOT / "targets.toml").read_text())
        return [Path(t["dest"].replace("~", str(self.home), 1)) for t in cfg["target"]]

    def test_apply_writes_all_targets(self):
        (self.cache / "palette.json").write_text((FIXTURES / "forest.json").read_text())
        r = self.run_apply()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertGreaterEqual(len(self.dests()), 8)
        for dest in self.dests():
            with self.subTest(dest.name):
                self.assertTrue(dest.is_file(), dest)
                self.assertNotIn("{{", dest.read_text())
        tokens = json.loads((self.cache / "tokens.json").read_text())
        self.assertEqual(tokens["accent"], theme.derive(load("forest"))["accent"])

    def test_apply_without_palette_uses_default(self):
        r = self.run_apply()
        self.assertEqual(r.returncode, 0, r.stderr)
        default = json.loads((ROOT / "default-palette.json").read_text())
        tokens = json.loads((self.cache / "tokens.json").read_text())
        self.assertEqual(tokens["accent"], theme.derive(default)["accent"])

    # --- wallust gives up on flat pictures ("Not enough colors!") ---

    def stubs(self, pixel=None):
        """A PATH with a wallust that always fails and, if `pixel` is given,
        an ffmpeg that returns a picture made of pixel(x, y)."""
        bin_dir = self.home / "bin"
        bin_dir.mkdir()
        (bin_dir / "wallust").write_text("#!/bin/sh\nexit 1\n")
        (bin_dir / "wallust").chmod(0o755)
        if pixel is not None:
            data = bytes(c for y in range(48) for x in range(48) for c in pixel(x, y))
            (self.home / "frame.raw").write_bytes(data)
            (bin_dir / "ffmpeg").write_text(
                f"#!{sys.executable}\nimport sys\n"
                f"sys.stdout.buffer.write(open({str(self.home / 'frame.raw')!r}, 'rb').read())\n")
            (bin_dir / "ffmpeg").chmod(0o755)
        (self.home / "wall.png").write_bytes(b"not really a picture")
        (self.cache / "palette.json").write_text((FIXTURES / "forest.json").read_text())
        return bin_dir

    def tokens(self):
        return json.loads((self.cache / "tokens.json").read_text())

    def test_failed_extraction_drops_the_previous_wallpapers_colours(self):
        path = self.stubs()
        r = self.run_apply("--image", str(self.home / "wall.png"), path=path)
        self.assertEqual(r.returncode, 0, r.stderr)
        default = json.loads((ROOT / "default-palette.json").read_text())
        self.assertEqual(self.tokens()["accent"], theme.derive(default)["accent"])

    def test_flat_wallpaper_gets_its_own_colours(self):
        path = self.stubs(pixel=lambda x, y: (30, 60, 200))
        r = self.run_apply("--image", str(self.home / "wall.png"), path=path)
        self.assertEqual(r.returncode, 0, r.stderr)
        hue = hls(self.tokens()["accent"])[0]
        self.assertTrue(200 <= hue <= 260, f"accent hue {hue:.0f} is not blue")

    def test_black_and_white_wallpaper_gives_a_neutral_accent(self):
        path = self.stubs(pixel=lambda x, y: (255, 255, 255) if (x // 6 + y // 6) % 2 else (0, 0, 0))
        r = self.run_apply("--image", str(self.home / "wall.png"), path=path)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(hls(self.tokens()["accent"])[2], 0.15)

    def test_odd_wallpaper_name_cannot_break_generated_files(self):
        odd = self.home / "it's #1 \"x\".jpg"
        odd.write_bytes(b"x")
        r = self.run_apply("--image", str(odd), path=self.stubs())
        self.assertEqual(r.returncode, 0, r.stderr)
        for dest in self.dests():
            with self.subTest(dest.name):
                self.assertNotIn(odd.name, dest.read_text())

    def test_extractor_uses_the_fast_backend(self):
        # "resized" needs over two minutes for an 8K 16-bit PNG, "thumb" three seconds
        cfg = tomllib.loads((ROOT.parent / "wallust" / "wallust.toml").read_text())
        self.assertEqual(cfg["backend"], "thumb")

    def test_apply_survives_broken_palette(self):
        (self.cache / "palette.json").write_text("{ not json")
        r = self.run_apply()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.home / ".config/hypr/colors.lua").is_file())

    def test_apply_reload_failure_is_nonfatal(self):
        targets = self.home / "targets.toml"
        (self.home / "t.tpl").write_text("{{accent}}")
        targets.write_text('neon = 0.5\n[[target]]\ntemplate = "%s"\ndest = "~/out"\nreload = "false"\n'
                           % (self.home / "t.tpl"))
        env = dict(os.environ, HOME=str(self.home), THEME_TARGETS=str(targets))
        r = subprocess.run([sys.executable, str(ROOT / "theme.py"), "apply"],
                           env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex((self.home / "out").read_text(), r"^#[0-9a-f]{6}$")

    def test_wallpaper_path_with_spaces(self):
        # generated files point at a fixed symlink, the symlink points at the picture
        pic = self.home / "мои обои" / "a b.jpg"
        pic.parent.mkdir()
        pic.write_bytes(b"x")
        r = self.run_apply("--image", str(pic), path=self.stubs())
        self.assertEqual(r.returncode, 0, r.stderr)
        link = self.cache / "wallpaper.img"
        self.assertEqual(link.resolve(), pic.resolve())
        self.assertIn(str(link), (self.home / ".config/wofi/style-dynamic.css").read_text())

    def test_neon_zero_means_no_glow(self):
        targets = self.home / "targets.toml"
        (self.home / "t.tpl").write_text("{{glow_rgba}}")
        targets.write_text('neon = 0\n[[target]]\ntemplate = "%s"\ndest = "~/out"\n' % (self.home / "t.tpl"))
        r = self.run_apply(targets=targets)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.home / "out").read_text().endswith(", 0.0)"))


if __name__ == "__main__":
    unittest.main()
