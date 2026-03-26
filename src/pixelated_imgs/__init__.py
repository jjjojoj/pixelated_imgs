"""Public package API for pixelated_imgs."""

from .core import (
    DEFAULT_STYLES,
    RenderConfig,
    Style,
    parse_styles,
    process_image,
    process_path,
    render_style,
)

__all__ = [
    "DEFAULT_STYLES",
    "RenderConfig",
    "Style",
    "parse_styles",
    "process_image",
    "process_path",
    "render_style",
]

__version__ = "0.2.0"
