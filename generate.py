import html
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import click


def parse_filename(name: str) -> tuple[int, str] | None:
    """Parse a preview image filename into (step_number, label) or None."""
    m = re.match(r"^(\d+)_preview_image_preview_(.+)\.png$", name)
    if not m:
        return None
    return int(m.group(1)), m.group(2)


def clean_label(raw: str) -> str:
    """Convert a raw label like 'profile_shot' to 'Victorian Dinner'."""
    return raw.replace("_", " ").title()


@dataclass
class GridData:
    steps: list[int] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)
    cells: dict[tuple[int, str], str] = field(default_factory=dict)


def build_grid(filenames: list[str]) -> GridData:
    """Build a grid structure from a list of preview image filenames."""
    steps_set: set[int] = set()
    labels_set: set[str] = set()
    cells: dict[tuple[int, str], str] = {}

    for name in filenames:
        parsed = parse_filename(name)
        if parsed is None:
            continue
        step, label = parsed
        steps_set.add(step)
        labels_set.add(label)
        cells[(step, label)] = name

    return GridData(
        steps=sorted(steps_set),
        labels=sorted(labels_set),
        cells=cells,
    )


class DebouncedCallback:
    """Coalesce rapid calls into a single invocation after a quiet period."""

    def __init__(self, callback, delay=0.5):
        self._callback = callback
        self._delay = delay
        self._timer = None
        self._lock = threading.Lock()

    def trigger(self):
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self._delay, self._callback)
            self._timer.start()


def generate_html(grid: GridData) -> str:
    """Generate a self-contained HTML page for the preview image grid."""
    # Build table rows
    header_cells = "<th>Step</th>"
    for label in grid.labels:
        header_cells += f"<th>{html.escape(clean_label(label))}</th>"

    body_rows = ""
    for row_idx, step in enumerate(grid.steps):
        body_rows += "<tr>"
        body_rows += f"<td class='step-cell'>{step}</td>"
        for col_idx, label in enumerate(grid.labels):
            filename = grid.cells.get((step, label))
            if filename:
                escaped = html.escape(filename, quote=True)
                body_rows += (
                    f'<td class="img-cell">'
                    f'<img src="{escaped}" alt="{html.escape(clean_label(label))} step {step}"'
                    f' data-row="{row_idx}" data-col="{col_idx}"'
                    f' loading="lazy">'
                    f"</td>"
                )
            else:
                body_rows += "<td></td>"
        body_rows += "</tr>\n"

    # JSON data for JS navigation — escape < > & to prevent XSS when embedded in <script>
    grid_json = (
        json.dumps({
            "steps": grid.steps,
            "labels": grid.labels,
            "cells": {
                f"{step},{label}": filename
                for (step, label), filename in grid.cells.items()
            },
        })
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LoRA Training Preview Grid</title>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: system-ui, -apple-system, sans-serif; background: #1a1a1a; color: #e0e0e0; }}
h1 {{ text-align: center; padding: 1rem; font-size: 1.2rem; font-weight: 400; color: #888; }}
.grid-container {{ overflow-x: auto; padding: 0 1rem 2rem; }}
table {{ border-collapse: collapse; width: 100%; table-layout: fixed; }}
th {{ position: sticky; top: 0; background: #1a1a1a; padding: 0.5rem; font-size: 0.85rem;
      font-weight: 600; text-align: center; border-bottom: 2px solid #333; z-index: 1; }}
td {{ padding: 2px; text-align: center; border-bottom: 1px solid #2a2a2a; }}
td.step-cell {{ font-size: 0.8rem; font-variant-numeric: tabular-nums; color: #999;
                width: 5rem; font-weight: 500; }}
td.img-cell img {{ width: 100%; display: block; cursor: pointer; border-radius: 2px;
                   transition: opacity 0.15s; }}
td.img-cell img:hover {{ opacity: 0.8; }}
td.img-cell img.active {{ outline: 2px solid #5bf; }}

/* Loupe overlay */
.loupe-overlay {{ display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.85);
                  z-index: 100; justify-content: center; align-items: center;
                  flex-direction: column; cursor: pointer; }}
.loupe-overlay.open {{ display: flex; }}
.loupe-overlay img {{ max-width: 80vw; max-height: 80vh; object-fit: contain; border-radius: 4px; }}
.loupe-overlay .step-label {{ margin-top: 0.75rem; font-size: 1.1rem; color: #ccc;
                              font-variant-numeric: tabular-nums; }}
</style>
</head>
<body>
<h1>LoRA Training Preview Grid</h1>
<div class="grid-container">
<table>
<thead><tr>{header_cells}</tr></thead>
<tbody>
{body_rows}</tbody>
</table>
</div>

<div class="loupe-overlay" id="loupe">
  <img id="loupe-img" src="" alt="Preview">
  <div class="step-label" id="loupe-step"></div>
</div>

<script>
const GRID = {grid_json};
const overlay = document.getElementById('loupe');
const loupeImg = document.getElementById('loupe-img');
const loupeStep = document.getElementById('loupe-step');
let currentRow = -1;
let currentCol = -1;

function openLoupe(row, col) {{
  const step = GRID.steps[row];
  const label = GRID.labels[col];
  const key = step + ',' + label;
  const filename = GRID.cells[key];
  if (!filename) return;

  currentRow = row;
  currentCol = col;
  loupeImg.src = filename;
  loupeImg.alt = label + ' step ' + step;
  loupeStep.textContent = 'Step ' + step;
  overlay.classList.add('open');
  highlightActive();
}}

function closeLoupe() {{
  overlay.classList.remove('open');
  currentRow = -1;
  currentCol = -1;
  highlightActive();
}}

function highlightActive() {{
  document.querySelectorAll('img.active').forEach(el => el.classList.remove('active'));
  if (currentRow >= 0 && currentCol >= 0) {{
    const img = document.querySelector(
      `img[data-row="${{currentRow}}"][data-col="${{currentCol}}"]`
    );
    if (img) img.classList.add('active');
  }}
}}

function move(dRow, dCol) {{
  let newRow = currentRow + dRow;
  let newCol = currentCol + dCol;
  if (newRow < 0 || newRow >= GRID.steps.length) return;
  if (newCol < 0 || newCol >= GRID.labels.length) return;
  openLoupe(newRow, newCol);
}}

document.querySelector('table').addEventListener('click', function(e) {{
  const img = e.target.closest('img[data-row]');
  if (!img) return;
  openLoupe(parseInt(img.dataset.row), parseInt(img.dataset.col));
}});

overlay.addEventListener('click', function(e) {{
  if (e.target === overlay) closeLoupe();
}});

document.addEventListener('keydown', function(e) {{
  if (!overlay.classList.contains('open')) return;
  switch (e.key) {{
    case 'Escape': closeLoupe(); break;
    case 'ArrowUp': move(-1, 0); e.preventDefault(); break;
    case 'ArrowDown': move(1, 0); e.preventDefault(); break;
    case 'ArrowLeft': move(0, -1); e.preventDefault(); break;
    case 'ArrowRight': move(0, 1); e.preventDefault(); break;
  }}
}});
</script>
</body>
</html>"""


def scan_and_generate(directory: Path, output: Path) -> None:
    """Scan directory for preview images and generate the HTML page."""
    filenames = [f for f in os.listdir(directory) if f.endswith(".png")]
    grid = build_grid(filenames)
    html_content = generate_html(grid)
    output.write_text(html_content)


@click.command()
@click.argument("directory", default=".", type=click.Path(exists=True, path_type=Path))
@click.option("--output", "-o", default="index.html", type=click.Path(path_type=Path),
              help="Output HTML file path")
@click.option("--watch", "-w", is_flag=True, help="Watch for changes and regenerate")
def main(directory: Path, output: Path, watch: bool) -> None:
    """Generate a preview grid page for LoRA training images."""
    directory = directory.resolve()
    if not output.is_absolute():
        output = directory / output

    scan_and_generate(directory, output)
    click.echo(f"Generated {output}")

    if watch:
        from watchdog.events import FileSystemEventHandler
        from watchdog.observers import Observer

        def regenerate():
            scan_and_generate(directory, output)
            click.echo(f"Regenerated {output}")

        debounced = DebouncedCallback(regenerate, delay=0.5)

        class Handler(FileSystemEventHandler):
            def on_any_event(self, event):
                if event.src_path.endswith(".png"):
                    debounced.trigger()

        observer = Observer()
        observer.schedule(Handler(), str(directory), recursive=False)
        observer.start()
        click.echo("Watching for changes... (Ctrl+C to stop)")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            observer.stop()
        observer.join()


if __name__ == "__main__":
    main()
