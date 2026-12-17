import re
from pathlib import Path

from frontend.design import components, tokens

ROOT = Path(__file__).resolve().parents[1]
HEX = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")


def test_brand_tokens_match_the_specification():
    assert (tokens.INK, tokens.MUTED, tokens.ACCENT, tokens.CANVAS) == ("#17324a", "#4d6370", "#2f6f74", "#f5f7f6")
    assert (tokens.SURFACE, tokens.LINE, tokens.GOOD, tokens.BAD) == ("#ffffff", "#dfe7e4", "#23704b", "#a5321f")
    assert tokens.FONT_SIZES == (12, 14, 16, 20, 28)
    assert tokens.SPACING == (4, 8, 12, 16, 24, 32)
    assert tokens.RADII == (8, 12, 16)
    assert len(tokens.CATEGORICAL) == len(set(tokens.CATEGORICAL)) == 6
    assert tokens.DIVERGING[len(tokens.DIVERGING) // 2] not in tokens.CATEGORICAL


def test_no_hardcoded_hex_outside_the_design_tokens():
    offenders = []
    for path in (ROOT / "frontend").rglob("*.py"):
        if path.name == "tokens.py":
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if HEX.search(line):
                offenders.append(f"{path.relative_to(ROOT)}:{number}")
    assert offenders == []


def test_theme_never_goes_below_12px():
    css = components._css()
    sizes = [float(value) for value in re.findall(r"font-size:\s*([\d.]+)px", css)]
    assert sizes and min(sizes) >= 12
    assert not re.search(r"font-size:\s*[\d.]+rem", css), "les tailles passent par les tokens en px"


def test_delta_tone_follows_indicator_direction():
    assert components.delta_tone(0.4, "higher_is_worse") == "bad"      # chômage en hausse
    assert components.delta_tone(-0.4, "higher_is_worse") == "good"
    assert components.delta_tone(2.0, "higher_is_better") == "good"    # PIB en hausse
    assert components.delta_tone(-2.0, "higher_is_better") == "bad"
    assert components.delta_tone(1.0, "neutral") == "neutral"
    assert components.delta_tone(0, "higher_is_better") == "neutral"


class _Slot:
    def __init__(self):
        self.html = ""

    def markdown(self, text, unsafe_allow_html=False):
        self.html += text


def test_kpi_card_shows_arrow_and_escapes_text():
    slot = _Slot()
    components.kpi_card(slot, "Taux <b>", "9,4 %", "T1 2026", delta=(-0.3, "-0,3 pt"))
    assert "▼ -0,3 pt" in slot.html and "is-good" in slot.html
    assert "&lt;b&gt;" in slot.html
    slot = _Slot()
    components.kpi_card(slot, "PIB", "1 000", delta=(5, "+5 %"), direction="higher_is_better")
    assert "▲ +5 %" in slot.html and "is-good" in slot.html


def test_insight_card_and_source_badge():
    slot = _Slot()
    components.insight_card("Le taux baisse.", figure="-0,3 pt", source="HCP", slot=slot)
    assert "-0,3 pt" in slot.html and "Source · HCP" in slot.html
    slot = _Slot()
    components.source_badge("HCP", "javascript:alert(1)", slot=slot)
    assert "href" not in slot.html
    slot = _Slot()
    components.source_badge("HCP", "https://www.data.gov.ma/x", slot=slot)
    assert 'href="https://www.data.gov.ma/x"' in slot.html


def test_navigation_has_one_file_per_page():
    home = (ROOT / "frontend/home.py").read_text(encoding="utf-8")
    pages = re.findall(r'st\.Page\("(views/[a-z_]+\.py)"', home)
    assert len(pages) == len(set(pages))
    for page in pages:
        assert (ROOT / "frontend" / page).exists(), page
