import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from build import analytics_tag, GA_NOTE  # noqa: E402


def test_tag_only_with_valid_id():
    assert analytics_tag({}) == ""
    assert analytics_tag({"ga4_id": ""}) == ""
    assert analytics_tag({"ga4_id": "G-ABC\"><script>"}) == ""
    tag = analytics_tag({"ga4_id": "G-AB12CD34EF"})
    assert "gtag/js?id=G-AB12CD34EF" in tag and "gtag('config','G-AB12CD34EF')" in tag
    assert "Googleアナリティクス" in GA_NOTE and "オプトアウト" in GA_NOTE
