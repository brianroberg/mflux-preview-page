# mflux-preview-page

A CLI tool that generates a static HTML page for evaluating preview images produced during LoRA training. It parses image filenames to build a grid where each column is a prompt and each row is a training step, making it easy to visually track how image quality evolves over the course of a training run.

## Features

- **Grid layout** -- columns for each preview prompt, rows for each training step, sized to fit the browser viewport width
- **Loupe overlay** -- click any thumbnail to see it enlarged at 80% of the viewport, with the step number displayed below
- **Keyboard navigation** -- arrow keys move through the grid while the loupe is open; Escape or click-outside closes it
- **Watch mode** -- automatically regenerates the page when images are added or removed
- **Dark theme** -- comfortable for extended image evaluation sessions

## Requirements

- Python 3.14+
- [uv](https://docs.astral.sh/uv/)

## Installation

```sh
git clone https://github.com/your-username/mflux-preview-page.git
cd mflux-preview-page
uv sync
```

## Image filename format

The tool expects PNG files matching this pattern:

```
{step_number}_preview_image_preview_{label}.png
```

| Component | Description | Example |
|-----------|-------------|---------|
| `step_number` | Zero-padded integer representing the training step | `0000050` |
| `label` | Underscore-separated descriptor for the preview prompt | `profile_shot` |

Example filenames:

```
0000000_preview_image_preview_headshot.png
0000050_preview_image_preview_headshot.png
0000000_preview_image_preview_full_length.png
0000050_preview_image_preview_full_length.png
```

Files that don't match this pattern are silently ignored.

## Usage

### Generate once

```sh
uv run python generate.py /path/to/images
```

This scans the directory, parses the filenames, and writes an `index.html` file into the same directory. Open it in a browser to view the grid.

### Watch for changes

```sh
uv run python generate.py /path/to/images --watch
```

Generates the page and then monitors the directory for added, modified, or removed `.png` files. The page is regenerated automatically on each change. Press `Ctrl+C` to stop.

### CLI reference

```
Usage: generate.py [OPTIONS] [DIRECTORY]
```

| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `DIRECTORY` | | `.` (current directory) | Path to the directory containing preview images. Must exist. |
| `--output PATH` | `-o` | `index.html` | Output HTML file path. Relative paths are resolved relative to `DIRECTORY`. |
| `--watch` | `-w` | off | Watch the directory for changes and regenerate the HTML file automatically. |
| `--help` | | | Show the help message and exit. |

### Examples

```sh
# Generate in the current directory
uv run python generate.py

# Generate from a specific directory with a custom output filename
uv run python generate.py ./training_output -o preview.html

# Watch mode for a long training run
uv run python generate.py ./training_output --watch
```

## Development

### Setup

```sh
uv sync
uv run playwright install chromium
```

### Run tests

```sh
uv run pytest
```

The test suite includes unit tests (`test_generate.py`) and Playwright browser tests (`test_browser.py`) that verify grid rendering, loupe interaction, and keyboard navigation.

### Lint

```sh
uv run ruff check
```

## License

MIT
