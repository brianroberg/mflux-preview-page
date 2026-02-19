"""Playwright tests for the generated HTML preview grid."""

import shutil
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from generate import scan_and_generate

SAMPLE_DIR = Path(__file__).parent
SAMPLE_IMAGES = [
    "0000000_preview_image_preview_full_length.png",
    "0000000_preview_image_preview_headshot.png",
    "0000050_preview_image_preview_full_length.png",
    "0000050_preview_image_preview_headshot.png",
]


@pytest.fixture()
def preview_page(tmp_path: Path, page: Page) -> Page:
    """Generate HTML from sample images and navigate to it."""
    for img in SAMPLE_IMAGES:
        src = SAMPLE_DIR / img
        if src.exists():
            shutil.copy(src, tmp_path / img)
        else:
            # Create a minimal 1x1 PNG for CI environments
            (tmp_path / img).write_bytes(
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
                b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00"
                b"\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00"
                b"\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
            )

    output = tmp_path / "index.html"
    scan_and_generate(tmp_path, output)
    page.goto(f"file://{output}")
    return page


def test_grid_shows_column_headers(preview_page: Page):
    expect(preview_page.locator("th").filter(has_text="Full Length")).to_be_visible()
    expect(preview_page.locator("th").filter(has_text="Headshot")).to_be_visible()


def test_grid_shows_step_numbers(preview_page: Page):
    expect(preview_page.locator("td.step-cell").filter(has_text="0").first).to_be_visible()
    expect(preview_page.locator("td.step-cell").filter(has_text="50")).to_be_visible()


def test_grid_shows_images(preview_page: Page):
    images = preview_page.locator("td.img-cell img")
    expect(images).to_have_count(4)


def test_click_image_opens_loupe(preview_page: Page):
    overlay = preview_page.locator("#loupe")
    expect(overlay).not_to_be_visible()

    # Click first image
    preview_page.locator("td.img-cell img").first.click()
    expect(overlay).to_be_visible()


def test_loupe_shows_step_number(preview_page: Page):
    preview_page.locator("td.img-cell img").first.click()
    step_label = preview_page.locator("#loupe-step")
    expect(step_label).to_contain_text("Step")


def test_escape_closes_loupe(preview_page: Page):
    overlay = preview_page.locator("#loupe")
    preview_page.locator("td.img-cell img").first.click()
    expect(overlay).to_be_visible()

    preview_page.keyboard.press("Escape")
    expect(overlay).not_to_be_visible()


def test_click_outside_closes_loupe(preview_page: Page):
    overlay = preview_page.locator("#loupe")
    preview_page.locator("td.img-cell img").first.click()
    expect(overlay).to_be_visible()

    # Click on the overlay background (not the image)
    overlay.click(position={"x": 5, "y": 5})
    expect(overlay).not_to_be_visible()


def test_arrow_keys_navigate_grid(preview_page: Page):
    loupe_img = preview_page.locator("#loupe-img")
    step_label = preview_page.locator("#loupe-step")

    # Click first image (row 0, col 0 = step 0, full_length)
    preview_page.locator('img[data-row="0"][data-col="0"]').click()
    src_before = loupe_img.get_attribute("src")
    expect(step_label).to_have_text("Step 0")

    # ArrowRight should move to next column (headshot)
    preview_page.keyboard.press("ArrowRight")
    src_after_right = loupe_img.get_attribute("src")
    assert src_before != src_after_right
    expect(step_label).to_have_text("Step 0")

    # ArrowDown should move to next row (step 50)
    preview_page.keyboard.press("ArrowDown")
    expect(step_label).to_have_text("Step 50")

    # ArrowLeft should move back to full_length column
    preview_page.keyboard.press("ArrowLeft")
    expect(step_label).to_have_text("Step 50")

    # ArrowUp should go back to step 0
    preview_page.keyboard.press("ArrowUp")
    expect(step_label).to_have_text("Step 0")


def test_arrow_keys_dont_go_out_of_bounds(preview_page: Page):
    step_label = preview_page.locator("#loupe-step")

    # Click top-left image
    preview_page.locator('img[data-row="0"][data-col="0"]').click()
    expect(step_label).to_have_text("Step 0")

    # ArrowUp from top row should stay at step 0
    preview_page.keyboard.press("ArrowUp")
    expect(step_label).to_have_text("Step 0")

    # ArrowLeft from leftmost column should stay
    preview_page.keyboard.press("ArrowLeft")
    expect(step_label).to_have_text("Step 0")
