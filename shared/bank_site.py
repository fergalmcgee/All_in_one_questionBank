from __future__ import annotations

from datetime import date
from typing import Any, Callable, Dict, Iterable, List

from .bank_helpers import available_bank_options


def landing_options(question_banks: Dict[str, Dict[str, Any]]) -> List[Dict[str, str]]:
    return available_bank_options(question_banks, sort_by_label=True)


def sitemap_urls(
    question_banks: Dict[str, Dict[str, Any]],
    *,
    index_url: str,
    practice_url: str | None,
    bank_url_for: Callable[[str], str],
) -> List[str]:
    urls = [index_url]
    if practice_url:
        urls.append(practice_url)
    for bank_id in question_banks.keys():
        urls.append(bank_url_for(bank_id))
    return urls


def render_robots_txt(*, sitemap_url: str, disallow_paths: Iterable[str]) -> str:
    lines = ["User-agent: *"]
    lines.extend(f"Disallow: {path}" for path in disallow_paths)
    lines.append("Allow: /")
    lines.append(f"Sitemap: {sitemap_url}")
    return "\n".join(lines) + "\n"


def render_sitemap_xml(urls: Iterable[str], *, lastmod: str | None = None) -> str:
    effective_lastmod = lastmod or date.today().isoformat()
    xml_entries = [
        f"  <url><loc>{loc}</loc><lastmod>{effective_lastmod}</lastmod></url>"
        for loc in urls
    ]
    xml = "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
    xml += "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n"
    xml += "\n".join(xml_entries)
    xml += "\n</urlset>"
    return xml
