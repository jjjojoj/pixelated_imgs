from __future__ import annotations

import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pixelated_imgs import RenderConfig, Style, process_image, process_path, render_style
from pixelated_imgs.cli import build_parser, main


def create_sample_image(path: Path) -> None:
    image = Image.new("RGB", (12, 12))
    for x in range(12):
        for y in range(12):
            if x < 6 and y < 6:
                color = (255, 0, 0)
            elif x >= 6 and y < 6:
                color = (0, 255, 0)
            elif x < 6 and y >= 6:
                color = (0, 0, 255)
            else:
                color = (255, 255, 0)
            image.putpixel((x, y), color)
    image.save(path)


class RenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.image = Image.new("RGB", (16, 16), (80, 120, 160))
        self.config = RenderConfig(radius=3, gap=1)

    def test_all_styles_preserve_dimensions(self) -> None:
        for style in Style:
            with self.subTest(style=style.value):
                rendered = render_style(self.image, style, self.config)
                self.assertEqual(rendered.size, self.image.size)
                self.assertEqual(rendered.mode, "RGB")

    def test_invalid_config_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            RenderConfig(radius=0)
        with self.assertRaises(ValueError):
            RenderConfig(radius=4, gap=-1)
        with self.assertRaises(ValueError):
            RenderConfig(radius=4, outline_width=0)

    def test_cli_defaults_match_tuned_render_defaults(self) -> None:
        args = build_parser().parse_args([])
        self.assertEqual(args.radius, 18)
        self.assertEqual(args.gap, 6)
        self.assertEqual(args.outline_width, 2)

    def test_process_image_writes_selected_styles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            input_path = tmp_path / "sample.png"
            output_dir = tmp_path / "out"
            create_sample_image(input_path)

            created = process_image(
                input_path=input_path,
                output_dir=output_dir,
                config=self.config,
                styles=[Style.DOTS_BLACK, Style.OUTLINED_MOSAIC],
            )

            self.assertEqual(len(created), 2)
            self.assertTrue((output_dir / "sample.dots-black.png").exists())
            self.assertTrue((output_dir / "sample.outlined-mosaic.png").exists())

    def test_process_path_handles_directories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            input_dir = tmp_path / "imgs"
            output_dir = tmp_path / "out"
            input_dir.mkdir()
            create_sample_image(input_dir / "one.png")
            create_sample_image(input_dir / "two.jpg")
            (input_dir / "notes.txt").write_text("skip me", encoding="utf-8")

            created = process_path(
                source=input_dir,
                output_dir=output_dir,
                config=self.config,
                styles=[Style.CIRCLES_BLACK],
            )

            self.assertEqual(len(created), 2)
            self.assertTrue((output_dir / "one.circles-black.png").exists())
            self.assertTrue((output_dir / "two.circles-black.jpg").exists())

    def test_cli_entrypoint_runs_successfully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            input_dir = tmp_path / "imgs"
            output_dir = tmp_path / "output"
            input_dir.mkdir()
            create_sample_image(input_dir / "sample.png")

            with redirect_stdout(StringIO()):
                exit_code = main(
                    [
                        str(input_dir),
                        "--output-dir",
                        str(output_dir),
                        "--style",
                        "dots-black",
                        "--radius",
                        "2",
                        "--gap",
                        "1",
                    ]
                )

            self.assertEqual(exit_code, 0)
            self.assertTrue((output_dir / "sample.dots-black.png").exists())


if __name__ == "__main__":
    unittest.main()
