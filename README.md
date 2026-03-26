# pixelated-imgs

[![CI](https://github.com/jjjojoj/pixelated_imgs/actions/workflows/ci.yml/badge.svg)](https://github.com/jjjojoj/pixelated_imgs/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-BSD-green)

Turn ordinary photos into pixel-art inspired artwork with a small Python CLI
built on top of [Pillow](https://python-pillow.org/).

This project began as a single experimental script. It has now been refactored
into a cleaner, testable package with a proper command-line interface, reusable
rendering API, and automated test workflow.

The latest pass also gives the default renders a stronger visual direction:
smaller grids, softer spacing, richer backgrounds, and more deliberate tile and
circle styling.

## Highlights

- Installable package with `pyproject.toml`
- CLI for processing a single file or a whole directory
- Reusable render pipeline under `src/pixelated_imgs`
- Automated tests plus GitHub Actions CI
- Backward-compatible `get_pixelated.py` entrypoint

## Example Output

Original image:

![Original image](https://github.com/jjjojoj/pixelated_imgs/assets/88077783/4bbeab13-7937-41d8-bf20-64377d636cb6)

Generated styles:

| Style | Preview |
| --- | --- |
| `dots-black` | ![dots-black](https://github.com/jjjojoj/pixelated_imgs/assets/88077783/10a2541f-23e1-44f7-9715-ae4d0afbe194) |
| `circles-black` | ![circles-black](https://github.com/jjjojoj/pixelated_imgs/assets/88077783/6dac7e0e-1915-4f18-92d8-3930ebb88504) |
| `dots-average` | ![dots-average](https://github.com/jjjojoj/pixelated_imgs/assets/88077783/38b54fa6-62dd-4951-b035-44db76a29c2f) |
| `outlined-mosaic` | ![outlined-mosaic](https://github.com/jjjojoj/pixelated_imgs/assets/88077783/2ea0adc1-1896-4be3-91bf-bb644327a38d) |

## Installation

For local development:

```bash
pip install -e .
```

If you only need the runtime dependency:

```bash
pip install Pillow
```

## Quick Start

Process every supported image inside `./imgs` and write the generated files to
`./output`:

```bash
pixelated-imgs imgs --output-dir output
```

Process a single image:

```bash
pixelated-imgs ./imgs/photo.jpg --output-dir ./output
```

Run the package directly:

```bash
python -m pixelated_imgs ./imgs/photo.jpg --style dots-black
```

Keep the original workflow:

```bash
python get_pixelated.py
```

The compatibility script still reads from `./imgs` and writes all generated
files to `./output`.

## Styles

| Style | Description | Legacy Alias |
| --- | --- | --- |
| `dots-black` | Matte dot field on a deep ink background | `c_b_b` |
| `circles-black` | Circular cutouts with more depth and spacing on dark ground | `s_i_c` |
| `dots-average` | Soft poster-like dots on a tone-matched gradient background | `p_c_i_b` |
| `outlined-mosaic` | Rounded mosaic tiles with ring details and subtle depth | `p_w_c` |

## CLI Usage

```bash
pixelated-imgs SOURCE \
  --output-dir output \
  --radius 18 \
  --gap 6 \
  --style dots-black \
  --style outlined-mosaic
```

Useful options:

- `--recursive` to scan nested folders
- `--overwrite` to replace existing generated files
- `--outline-width` to control the outlined mosaic stroke

Default values are tuned for a denser, more poster-like look:

- `radius=18`
- `gap=6`
- `outline-width=2`

Supported input formats:

- `.png`
- `.jpg`
- `.jpeg`
- `.bmp`
- `.webp`

Generated files follow this naming pattern:

```text
<original-name>.<style><original-extension>
```

Example:

```text
photo.dots-black.png
photo.outlined-mosaic.png
```

## Development

Run the test suite:

```bash
python -m unittest discover -s tests -v
```
