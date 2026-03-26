"""Core rendering and batch-processing utilities."""

from __future__ import annotations

import colorsys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Iterable, Iterator

from PIL import Image, ImageDraw, ImageFilter, ImageStat


Color = tuple[int, int, int]
SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
WHITE: Color = (255, 255, 255)
INK: Color = (18, 18, 24)
DEEP_INK: Color = (8, 10, 16)
PAPER: Color = (244, 236, 224)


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

    radius: int = 18
    gap: int = 6
    outline_width: int = 2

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
    accent = sample_region_color(image, method="mean")
    output = create_vertical_gradient(
        image.size,
        top=blend_color(INK, accent, 0.08),
        bottom=blend_color(DEEP_INK, accent, 0.04),
    ).convert("RGBA")
    shadow_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow_layer)
    draw = ImageDraw.Draw(output)
    step = config.diameter + config.gap
    for box in iter_boxes(image.size, step=step, box_size=config.diameter):
        shape_box = centered_box(box, scale=0.82)
        shadow_draw.ellipse(
            to_draw_box(offset_box(shape_box, dy=max(1, config.gap // 2))),
            fill=(0, 0, 0, 110),
        )
    output.alpha_composite(shadow_layer.filter(ImageFilter.GaussianBlur(radius=5)))

    for box in iter_boxes(image.size, step=step, box_size=config.diameter):
        shape_box = centered_box(box, scale=0.82)
        color = enhance_color(
            sample_region_color(image.crop(box), method="median"),
            saturation=1.18,
            lightness=1.02,
        )
        draw.ellipse(
            to_draw_box(shape_box),
            fill=color,
            outline=blend_color(color, PAPER, 0.18),
            width=1,
        )
    return output.convert("RGB")


def render_circles_on_black(image: Image.Image, config: RenderConfig) -> Image.Image:
    accent = sample_region_color(image, method="mean")
    output = create_vertical_gradient(
        image.size,
        top=blend_color(INK, accent, 0.12),
        bottom=blend_color(DEEP_INK, accent, 0.06),
    ).convert("RGBA")
    shadow_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow_layer)
    draw = ImageDraw.Draw(output)
    step = config.diameter + config.gap
    for box in iter_boxes(image.size, step=step, box_size=config.diameter):
        shape_box = centered_box(box, scale=0.9)
        shadow_draw.ellipse(
            to_draw_box(offset_box(shape_box, dy=max(1, config.gap // 3))),
            fill=(0, 0, 0, 95),
        )
    output.alpha_composite(shadow_layer.filter(ImageFilter.GaussianBlur(radius=4)))

    for box in iter_boxes(image.size, step=step, box_size=config.diameter):
        shape_box = centered_box(box, scale=0.9)
        width, height = box_dimensions(shape_box)
        region = image.crop(box).resize((width, height), Image.Resampling.LANCZOS)
        region = region.convert("RGBA")
        mask = Image.new("L", (width, height), 0)
        ImageDraw.Draw(mask).ellipse(
            (0, 0, max(width - 1, 0), max(height - 1, 0)),
            fill=255,
        )
        region.putalpha(mask)
        output.alpha_composite(region, dest=shape_box[:2])
        rim_color = blend_color(sample_region_color(image.crop(box), method="mean"), PAPER, 0.18)
        draw.ellipse(to_draw_box(shape_box), outline=rim_color, width=1)
    return output.convert("RGB")


def render_dots_on_average_background(
    image: Image.Image, config: RenderConfig
) -> Image.Image:
    average = sample_region_color(image, method="mean")
    background = create_vertical_gradient(
        image.size,
        top=blend_color(average, PAPER, 0.62),
        bottom=blend_color(enhance_color(average, saturation=0.9, lightness=0.86), INK, 0.18),
    )
    output = background.convert("RGBA")
    shadow_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow_layer)
    draw = ImageDraw.Draw(output)
    step = config.diameter + config.gap
    for box in iter_boxes(image.size, step=step, box_size=config.diameter):
        shape_box = centered_box(box, scale=0.78)
        shadow_draw.ellipse(
            to_draw_box(offset_box(shape_box, dy=max(1, config.gap // 2))),
            fill=(0, 0, 0, 45),
        )
    output.alpha_composite(shadow_layer.filter(ImageFilter.GaussianBlur(radius=5)))

    for box in iter_boxes(image.size, step=step, box_size=config.diameter):
        shape_box = centered_box(box, scale=0.78)
        color = enhance_color(
            sample_region_color(image.crop(box), method="mean"),
            saturation=1.25,
            lightness=0.98,
        )
        draw.ellipse(
            to_draw_box(shape_box),
            fill=color,
            outline=blend_color(color, INK, 0.22),
            width=1,
        )
    return output.convert("RGB")


def render_outlined_mosaic(image: Image.Image, config: RenderConfig) -> Image.Image:
    cell_size = config.diameter
    average = sample_region_color(image, method="mean")
    output = create_vertical_gradient(
        image.size,
        top=blend_color(average, PAPER, 0.48),
        bottom=blend_color(average, DEEP_INK, 0.16),
    ).convert("RGBA")
    shadow_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow_layer)
    draw = ImageDraw.Draw(output)
    for box in iter_boxes(image.size, step=cell_size, box_size=cell_size):
        tile_box = centered_box(box, scale=0.92)
        corner_radius = max(2, min(tile_box[2] - tile_box[0], tile_box[3] - tile_box[1]) // 5)
        shadow_draw.rounded_rectangle(
            to_draw_box(offset_box(tile_box, dy=max(1, config.gap // 3))),
            radius=corner_radius,
            fill=(0, 0, 0, 65),
        )
    output.alpha_composite(shadow_layer.filter(ImageFilter.GaussianBlur(radius=4)))

    for box in iter_boxes(image.size, step=cell_size, box_size=cell_size):
        tile_box = centered_box(box, scale=0.92)
        tile_color = enhance_color(
            sample_region_color(image.crop(box), method="mean"),
            saturation=1.1,
            lightness=0.94,
        )
        corner_radius = max(2, min(tile_box[2] - tile_box[0], tile_box[3] - tile_box[1]) // 5)
        draw.rounded_rectangle(
            to_draw_box(tile_box),
            radius=corner_radius,
            fill=tile_color,
            outline=blend_color(tile_color, INK, 0.3),
            width=1,
        )

        ring_box = centered_box(tile_box, scale=0.62)
        if ring_box[2] > ring_box[0] and ring_box[3] > ring_box[1]:
            draw.ellipse(
                to_draw_box(ring_box),
                outline=blend_color(tile_color, INK, 0.56),
                width=config.outline_width,
            )
            highlight_box = centered_box(ring_box, scale=0.28)
            draw.ellipse(
                to_draw_box(offset_box(highlight_box, dx=-1, dy=-1)),
                fill=blend_color(tile_color, WHITE, 0.18),
            )
    return output.convert("RGB")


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


def create_vertical_gradient(
    size: tuple[int, int], *, top: Color, bottom: Color
) -> Image.Image:
    """Create a simple vertical gradient image."""

    width, height = size
    gradient = Image.new("RGB", size)
    draw = ImageDraw.Draw(gradient)
    for y in range(height):
        ratio = 0 if height <= 1 else y / (height - 1)
        draw.line((0, y, width, y), fill=blend_color(top, bottom, ratio))
    return gradient


def enhance_color(color: Color, *, saturation: float, lightness: float) -> Color:
    """Apply a small HLS adjustment to make the palette feel more intentional."""

    red, green, blue = (channel / 255 for channel in color)
    hue, luminance, sat = colorsys.rgb_to_hls(red, green, blue)
    sat = clamp_float(sat * saturation)
    luminance = clamp_float(luminance * lightness)
    enhanced = colorsys.hls_to_rgb(hue, luminance, sat)
    return tuple(int(round(channel * 255)) for channel in enhanced)


def blend_color(start: Color, end: Color, ratio: float) -> Color:
    """Blend two RGB colors together."""

    ratio = clamp_float(ratio)
    return tuple(
        int(round(a + (b - a) * ratio))
        for a, b in zip(start, end)
    )


def clamp_float(value: float) -> float:
    return max(0.0, min(1.0, value))


def box_dimensions(box: tuple[int, int, int, int]) -> tuple[int, int]:
    return (max(1, box[2] - box[0]), max(1, box[3] - box[1]))


def centered_box(
    box: tuple[int, int, int, int],
    *,
    scale: float,
) -> tuple[int, int, int, int]:
    """Return a smaller box centered inside the given crop-style box."""

    left, top, right, bottom = box
    width = max(1, right - left)
    height = max(1, bottom - top)
    target_width = max(1, int(round(width * scale)))
    target_height = max(1, int(round(height * scale)))
    offset_x = max(0, (width - target_width) // 2)
    offset_y = max(0, (height - target_height) // 2)
    return (
        left + offset_x,
        top + offset_y,
        left + offset_x + target_width,
        top + offset_y + target_height,
    )


def offset_box(
    box: tuple[int, int, int, int],
    *,
    dx: int = 0,
    dy: int = 0,
) -> tuple[int, int, int, int]:
    """Shift a crop-style box by a fixed offset."""

    left, top, right, bottom = box
    return (left + dx, top + dy, right + dx, bottom + dy)


def to_draw_box(box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Convert a crop-style box into a drawing box with inclusive bounds."""

    left, top, right, bottom = box
    return (left, top, max(left, right - 1), max(top, bottom - 1))
