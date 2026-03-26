"""Command-line interface for pixelated image generation."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from . import __version__
from .core import DEFAULT_STYLES, RenderConfig, Style, parse_styles, process_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pixelated-imgs",
        description="Generate pixel-art inspired image variants from a file or directory.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "source",
        nargs="?",
        default="imgs",
        help="Source image file or directory.",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        default="output",
        help="Directory where generated images will be written.",
    )
    parser.add_argument(
        "--radius",
        type=int,
        default=18,
        help="Base radius in pixels used by the circle-based styles.",
    )
    parser.add_argument(
        "--gap",
        type=int,
        default=6,
        help="Spacing between generated shapes in pixels.",
    )
    parser.add_argument(
        "--outline-width",
        type=int,
        default=2,
        help="Outline width for the outlined mosaic style.",
    )
    parser.add_argument(
        "--style",
        dest="styles",
        action="append",
        metavar="STYLE",
        help=(
            "Style to generate. Repeat the flag to select multiple styles. "
            f"Available values: {', '.join(style.value for style in Style)}. "
            "Original shorthand names such as c_b_b are also accepted."
        ),
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Search directories recursively for supported image files.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite files that already exist in the output directory.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = RenderConfig(
            radius=args.radius,
            gap=args.gap,
            outline_width=args.outline_width,
        )
        styles = parse_styles(args.styles) if args.styles else list(DEFAULT_STYLES)
        created_files = process_path(
            source=Path(args.source),
            output_dir=Path(args.output_dir),
            config=config,
            styles=styles,
            recursive=args.recursive,
            overwrite=args.overwrite,
        )
    except (FileNotFoundError, ValueError) as exc:
        parser.exit(status=2, message=f"error: {exc}\n")

    for file_path in created_files:
        print(file_path)

    print(
        f"Generated {len(created_files)} file(s) across "
        f"{len(styles)} style(s) in {Path(args.output_dir).resolve()}"
    )
    return 0
