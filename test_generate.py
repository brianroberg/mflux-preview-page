import time

from generate import (
    DebouncedCallback,
    GridData,
    build_grid,
    clean_label,
    generate_html,
    parse_filename,
    scan_and_generate,
)


def test_parse_filename_extracts_step_and_label():
    result = parse_filename("0000050_preview_image_preview_headshot.png")
    assert result == (50, "headshot")


def test_parse_filename_extracts_multi_word_label():
    result = parse_filename("0000000_preview_image_preview_profile_shot.png")
    assert result == (0, "profile_shot")


def test_parse_filename_returns_none_for_non_matching():
    result = parse_filename("readme.txt")
    assert result is None


def test_clean_label_single_word():
    assert clean_label("headshot") == "Headshot"


def test_clean_label_multi_word():
    assert clean_label("profile_shot") == "Profile Shot"


def test_build_grid_organizes_by_step_and_label():
    filenames = [
        "0000050_preview_image_preview_headshot.png",
        "0000000_preview_image_preview_headshot.png",
        "0000050_preview_image_preview_full_length.png",
        "0000000_preview_image_preview_full_length.png",
    ]
    grid = build_grid(filenames)
    assert grid.steps == [0, 50]
    assert grid.labels == ["full_length", "headshot"]
    assert grid.cells[(0, "headshot")] == "0000000_preview_image_preview_headshot.png"
    assert grid.cells[(50, "full_length")] == "0000050_preview_image_preview_full_length.png"


def test_build_grid_ignores_non_matching_files():
    filenames = [
        "0000050_preview_image_preview_headshot.png",
        "readme.txt",
        "index.html",
    ]
    grid = build_grid(filenames)
    assert grid.steps == [50]
    assert grid.labels == ["headshot"]


def test_build_grid_empty_input():
    grid = build_grid([])
    assert grid.steps == []
    assert grid.labels == []
    assert grid.cells == {}


def test_generate_html_contains_column_headers():
    grid = build_grid([
        "0000000_preview_image_preview_headshot.png",
        "0000000_preview_image_preview_full_length.png",
    ])
    html = generate_html(grid)
    assert "Headshot" in html
    assert "Full Length" in html


def test_generate_html_contains_step_numbers():
    grid = build_grid([
        "0000000_preview_image_preview_headshot.png",
        "0000050_preview_image_preview_headshot.png",
    ])
    html = generate_html(grid)
    assert ">0</td>" in html or ">0</th>" in html
    assert ">50</td>" in html or ">50</th>" in html


def test_generate_html_contains_image_tags():
    grid = build_grid([
        "0000050_preview_image_preview_headshot.png",
    ])
    html = generate_html(grid)
    assert "0000050_preview_image_preview_headshot.png" in html
    assert "<img" in html


def test_generate_html_contains_loupe_overlay():
    grid = build_grid([
        "0000050_preview_image_preview_headshot.png",
    ])
    html = generate_html(grid)
    assert "loupe" in html.lower() or "overlay" in html.lower()


def test_generate_html_contains_keyboard_navigation():
    grid = build_grid([
        "0000050_preview_image_preview_headshot.png",
    ])
    html = generate_html(grid)
    assert "keydown" in html or "ArrowLeft" in html


def test_generate_html_escapes_dangerous_chars_in_script_block():
    """Ensure < > & in data don't break out of the inline <script> tag."""
    grid = GridData(
        steps=[0],
        labels=["evil</script><script>alert(1)//"],
        cells={(0, "evil</script><script>alert(1)//"): "evil.png"},
    )
    result = generate_html(grid)
    # Count how many </script> appear in the entire HTML.
    # There should be exactly one: the legitimate closing tag at the end.
    count = result.count("</script>")
    assert count == 1, (
        f"Expected exactly 1 </script> (the real closing tag), found {count}. "
        "This means dangerous characters in data are not being escaped."
    )


def test_scan_and_generate_writes_html_file(tmp_path):
    # Create fake image files
    (tmp_path / "0000000_preview_image_preview_headshot.png").write_bytes(b"fake")
    (tmp_path / "0000050_preview_image_preview_headshot.png").write_bytes(b"fake")
    (tmp_path / "readme.txt").write_text("ignore me")

    output = tmp_path / "index.html"
    scan_and_generate(tmp_path, output)

    assert output.exists()
    content = output.read_text()
    assert "Headshot" in content
    assert "0000000_preview_image_preview_headshot.png" in content
    assert "0000050_preview_image_preview_headshot.png" in content


def test_scan_and_generate_custom_output_path(tmp_path):
    (tmp_path / "0000000_preview_image_preview_full_length.png").write_bytes(b"fake")

    output = tmp_path / "custom.html"
    scan_and_generate(tmp_path, output)

    assert output.exists()
    assert "Full Length" in output.read_text()


def test_debounced_callback_fires_after_delay():
    calls = []
    debounced = DebouncedCallback(lambda: calls.append(1), delay=0.1)
    debounced.trigger()
    assert calls == [], "Should not fire immediately"
    time.sleep(0.2)
    assert calls == [1], "Should fire once after delay"


def test_debounced_callback_coalesces_rapid_triggers():
    calls = []
    debounced = DebouncedCallback(lambda: calls.append(1), delay=0.15)
    # Fire 5 times in rapid succession
    for _ in range(5):
        debounced.trigger()
        time.sleep(0.02)
    # Wait for the debounce to settle
    time.sleep(0.3)
    assert calls == [1], f"Expected 1 call, got {len(calls)}"


def test_debounced_callback_fires_again_after_settling():
    calls = []
    debounced = DebouncedCallback(lambda: calls.append(1), delay=0.1)
    # First burst
    debounced.trigger()
    time.sleep(0.2)
    assert calls == [1]
    # Second burst after settling
    debounced.trigger()
    time.sleep(0.2)
    assert calls == [1, 1]
