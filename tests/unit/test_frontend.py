from pathlib import Path


def test_static_assets_exist():
    static_dir = Path(__file__).resolve().parents[2] / "app" / "static"
    assert static_dir.is_dir(), "O diretório app/static deve existir."

    index_html = static_dir / "index.html"
    assert index_html.is_file(), "index.html deve existir."
    content = index_html.read_text(encoding="utf-8")
    assert "<form id=\"shorten-form\"" in content
    assert "id=\"links-table\"" in content
    assert "id=\"stats-modal\"" in content
    assert "id=\"daily-chart-wrapper\"" in content
    assert "id=\"browser-chart-wrapper\"" in content

    css_file = static_dir / "css" / "style.css"
    assert css_file.is_file(), "style.css deve existir."
    css_content = css_file.read_text(encoding="utf-8")
    assert "--bg-canvas" in css_content
    assert "--primary" in css_content

    js_api = static_dir / "js" / "api.js"
    assert js_api.is_file(), "api.js deve existir."

    js_charts = static_dir / "js" / "charts.js"
    assert js_charts.is_file(), "charts.js deve existir."

    js_app = static_dir / "js" / "app.js"
    assert js_app.is_file(), "app.js deve existir."
