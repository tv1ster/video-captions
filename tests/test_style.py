import pytest

from captions.style import Style, StyleError, ass_color, load_style


def write(tmp_path, text):
    path = tmp_path / "style.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_partial_override_keeps_other_defaults(tmp_path):
    style = load_style(write(tmp_path, 'highlight_color = "#00ff00"\n'))
    assert style.highlight_color == "#00FF00"
    assert style == Style(highlight_color="#00FF00")


def test_typo_key_error_names_the_key(tmp_path):
    with pytest.raises(StyleError, match="higlight_color"):
        load_style(write(tmp_path, 'higlight_color = "#00FF00"\n'))


@pytest.mark.parametrize("value", ['"green"', '"#00FF0"', '"00FF00"', '"#GG0000"', "65280"])
def test_invalid_color(tmp_path, value):
    with pytest.raises(StyleError, match="highlight_color"):
        load_style(write(tmp_path, f"highlight_color = {value}\n"))


@pytest.mark.parametrize(
    "line, key",
    [
        ("font_size = 5", "font_size"),
        ("font_size = 80.5", "font_size"),
        ("max_words = 0", "max_words"),
        ("word_spacing = -5", "word_spacing"),
        ("position = 1.2", "position"),
        ("highlight_scale = true", "highlight_scale"),
        ('case = "title"', "case"),
        ('font = "missing.ttf"', "font"),
    ],
)
def test_out_of_range_values_name_the_key(tmp_path, line, key):
    with pytest.raises(StyleError, match=key):
        load_style(write(tmp_path, line + "\n"))


def test_font_path_resolves_relative_to_style_file(tmp_path):
    (tmp_path / "My.ttf").write_bytes(b"")
    style = load_style(write(tmp_path, 'font = "My.ttf"\n'))
    assert style.font_path() == (tmp_path / "My.ttf").resolve()


def test_bundled_font_exists():
    assert Style().font_path().is_file()


def test_ass_color_reverses_channels():
    assert ass_color("#FFE000") == "00E0FF"
    assert ass_color("#123456") == "563412"
