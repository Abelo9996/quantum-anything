"""A small badge for a README: the result of the last swap test."""

from __future__ import annotations

import html


def _width(text: str) -> int:
    return int(len(text) * 6.6) + 12


def badge(agile: bool, profiles: int) -> str:
    label = "crypto-agile"
    message = f"{profiles} algorithm sets" if agile else "not yet"
    color = "#2ea44f" if agile else "#d73a49"
    left, right = _width(label), _width(message)
    total = left + right
    title = html.escape(f"{label}: {message}")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" role="img" aria-label="{title}">
<title>{title}</title>
<clipPath id="r"><rect width="{total}" height="20" rx="3"/></clipPath>
<g clip-path="url(#r)"><rect width="{left}" height="20" fill="#555"/><rect x="{left}" width="{right}" height="20" fill="{color}"/></g>
<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">
<text x="{left / 2}" y="14">{label}</text><text x="{left + right / 2}" y="14">{html.escape(message)}</text>
</g></svg>
"""
