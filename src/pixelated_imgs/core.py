"""Core rendering and batch-processing utilities."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Iterable, Iterator

from PIL import Image, ImageDraw, ImageStat


Color = tuple[int, int, int]
SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
BLACK: Color = (0, 0, 0)


class Style(str, Enum):
    """Supported render styles."""

    DOTS_BLACK = "dots-black"
    CIRCLES_BLACK = "circles-black"
    DOTS_AVERAGE = "dots-average"
    OUTLINED_MOSAIC = "outlined-mosaic"


DEFAULT_STYLES = tuple(Style)
STYLE_ALIASES = {
    "c-b-b": Style.DOTS_BLACK,
    "c_b_b": Style.DOTS_BLACK,
    "pixelated-black": Style.DOTS_BLACK,
    "pixelated_b": Style.DOTS_BLACK,
    "s-i-c": Style.CIRCLES_BLACK,
    "s_i_c": Style.CIRCLES_BLACK,
    "circles": Style.CIRCLES_BLACK,
    "p-c-i-b": Style.DOTS_AVERAGE,
    "p_c_i_b": Style.DOTS_AVERAGE,
    "pixelated-average": Style.DOTS_AVERAGE,
    "p-w-c": Style.OUTLINED_MOSAIC,
    "p_w_c": Style.OUTLINED_MOSAIC,
    "pixelated-original": Style.OUTLINED_MOSAIC,
}


@dataclass(frozen=True, slots=True)
class RenderConfig:
    """Configuration shared by all render styles."""

    radius: int = 30
    gap: int = 4
    outline_width: int = 1

    def __post_init__(self) -> None:
        if self.radius < 1:
            raise ValueError("radius must be at least 1")
        if self.gap < 0:
            raise ValueError("gap cannot be negative")
        if self.outline_width < 1:
            raise ValueError("outline_width must be at least 1")

    @property
    def diameter(self) -> int:
        return self.radius * 2


def parse_styles(style_names: Iterable[str]) -> list[Style]:
    """Parse CLI style names, including legacy aliases."""

    resolved: list[Style] = []
    for raw_name in style_names:
        normalized = raw_name.strip().lower().replace("_", "-")
        if normalized == "all":
            return list(DEFAULT_STYLES)
        style = STYLE_ALIASES.get(normalized)
        if style is None:
            try:
                style = Style(normalized)
            except ValueError as exc:
                available = ", ".join(style.value for style in Style)
                raise ValueError(
                    f"unknown style '{raw_name}'. Available styles: {available}"
                ) from exc
        if style not in resolved:
            resolved.append(style)
    if not resolved:
        raise ValueError("at least one style must be selected")
    return resolved


def open_image(path: Path) -> Image.Image:
    """Load an image from disk and normalize it to RGB mode."""

    with Image.open(path) as image:
        return image.convert("RGB")


def find_images(source: Path, recursive: bool = False) -> list[Path]:
    """Return supported image files from a file or directory source."""

    source = source.expanduser().resolve()
    if not source.exists():
        raise FileNotFoundError(f"source path does not exist: {source}")
    if source.is_file():
        if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"unsupported image format: {source.suffix}")
        return [source]

    pattern = "**/*" if recursive else "*"
    images = sorted(
        path
        for path in source.glob(pattern)
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    if not images:
        raise ValueError(f"no supported images found in {source}")
    return images


def process_path(
    source: Path,
    output_dir: Path,
    config: RenderConfig,
    styles: Iterable[Style] = DEFAULT_STYLES,
    recursive: bool = False,
    overwrite: bool = False,
) -> list[Path]:
    """Process every supported image found in the provided source path."""

    created_files: list[Path] = []
    for image_path in find_images(source, recursive=recursive):
        created_files.extend(
            process_image(
                input_path=image_path,
                output_dir=output_dir,
                config=config,
                styles=styles,
                overwrite=overwrite,
            )
        )
    return created_files


def process_image(
    input_path: Path,
    output_dir: Path,
    config: RenderConfig,
    styles: Iterable[Style] = DEFAULT_STYLES,
    overwrite: bool = False,
) -> list[Path]:
    """Render one image into one or more styles."""

    image = open_image(input_path)
    output_dir = output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    selected_styles = list(styles)
    created_files: list[Path] = []
    for style in selected_styles:
        destination = output_dir / build_output_name(input_path, style)
        if destination.exists() and not overwrite:
            continue
        rendered = render_style(image, style, config)
        rendered.save(destination)
        created_files.append(destination)
    return created_files


def build_output_name(input_path: Path, style: Style) -> str:
    suffix = input_path.suffix.lower() or ".png"
    return f"{input_path.stem}.{style.value}{suffix}"


def render_style(image: Image.Image, style: Style, config: RenderConfig) -> Image.Image:
    """Dispatch to a specific renderer."""

    renderers = {
        Style.DOTS_BLACK: render_dots_on_black,
        Style.CIRCLES_BLACK: render_circles_on_black,
        Style.DOTS_AVERAGE: render_dots_on_average_background,
        Style.OUTLINED_MOSAIC: render_outlined_mosaic,
    }
    return renderers[style](image, config)


def render_dots_on_black(image: Image.Image, config: RenderConfig) -> Image.Image:
    output = Image.new("RGB", image.size, BLACK)
    draw = ImageDraw.Draw(output)
    step = config.diameter + config.gap
    for box in iter_boxes(image.size, step=step, box_size=config.diameter):
        draw.ellipse(
            to_draw_box(box),
            fill=sample_region_color(image.crop(box), method="median"),
        )
    return output


def render_circles_on_black(image: Image.Image, config: RenderConfig) -> Image.Image:
    output = Image.new("RGB", image.size, BLACK)
    step = config.diameter + config.gap
    for box in iter_boxes(image.size, step=step, box_size=config.diameter):
        region = image.crop(box).convert("RGB")
        mask = Image.new("L", region.size, 0)
        ImageDraw.Draw(mask).ellipse(
            (0, 0, max(region.width - 1, 0), max(region.height - 1, 0)),
            fill=255,
        )
        output.paste(region, box[:2], mask)
    return output


def render_dots_on_average_background(
    image: Image.Image, config: RenderConfig
) -> Image.Image:
    output = Image.new("RGB", image.size, sample_region_color(image, method="mean"))
    draw = ImageDraw.Draw(output)
    step = config.diameter + config.gap
    for box in iter_boxes(image.size, step=step, box_size=config.diameter):
        draw.ellipse(
            to_draw_box(box),
            fill=sample_region_color(image.crop(box), method="mean"),
        )
    return output


def render_outlined_mosaic(image: Image.Image, config: RenderConfig) -> Image.Image:
    cell_size = config.diameter
    inset = min(config.gap // 2, max(config.radius - 1, 0))

    output = Image.new("RGB", image.size)
    draw = ImageDraw.Draw(output)
    for box in iter_boxes(image.size, step=cell_size, box_size=cell_size):
        draw.rectangle(
            to_draw_box(box),
            fill=sample_region_color(image.crop(box), method="mean"),
        )

        outline_box = (
            box[0] + inset,
            box[1] + inset,
            box[2] - inset,
            box[3] - inset,
        )
        if outline_box[2] > outline_box[0] and outline_box[3] > outline_box[1]:
            draw.ellipse(
                to_draw_box(outline_box),
                outline=BLACK,
                width=config.outline_width,
            )
    return output


def iter_boxes(
    size: tuple[int, int],
    *,
    step: int,
    box_size: int,
) -> Iterator[tuple[int, int, int, int]]:
    """Yield clipped image boxes across the canvas."""

    if step < 1:
        raise ValueError("step must be at least 1")
    if box_size < 1:
        raise ValueError("box_size must be at least 1")

    width, height = size
    for left in range(0, width, step):
        for top in range(0, height, step):
            right = min(left + box_size, width)
            bottom = min(top + box_size, height)
            yield (left, top, right, bottom)


def sample_region_color(region: Image.Image, *, method: str = "mean") -> Color:
    """Return a representative RGB color for the provided region."""

    stats = ImageStat.Stat(region)
    if method == "median":
        values = stats.median[:3]
    elif method == "mean":
        values = stats.mean[:3]
    else:
        raise ValueError(f"unsupported color sampling method: {method}")
    return tuple(int(round(channel)) for channel in values)


def to_draw_box(box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Convert a crop-style box into a drawing box with inclusive bounds."""

    left, top, right, bottom = box
    return (left, top, max(left, right - 1), max(top, bottom - 1))
