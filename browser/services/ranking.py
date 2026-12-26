"""
Búsqueda sin filtros ocultos: se muestran todos los resultados, ordenados por
afinidad con el video, y cada coincidencia queda como etiqueta para filtrar.
"""
import logging
import re

from browser.services.config import get_preferred_user, get_preferred_words
from browser.services.subtitle_types import to_subtitle_results
from browser.services.subx import filter_by_quality, filter_by_resolution

logger = logging.getLogger(__name__)

# Un año que no abre la consulta: "Serie 2013 S01" o "Película (2024)".
_LOOSE_YEAR = re.compile(r"\s+[\(\[]?(?:19|20)\d{2}[\)\]]?(?=\s|$)")


def find(query: str, year: str, fetch) -> tuple[list[dict], str]:
    """
    Busca con `fetch(título, año)` y va soltando el año si no hay resultados.
    Retorna (resultados, aviso) — aviso "" si sirvió la consulta tal cual.
    """
    raw = fetch(query, year)
    if raw:
        return raw, ""

    if year:
        raw = fetch(query, "")
        if raw:
            return raw, f"Sin resultados con el año {year}: se buscó sin filtrar por año."

    without_year = _LOOSE_YEAR.sub("", query)
    if without_year and without_year != query:
        raw = fetch(without_year, "")
        if raw:
            return raw, f"Sin resultados para «{query}»: se buscó «{without_year}»."

    return [], ""


def rank(raw: list[dict], release_type: str, resolution: str) -> tuple[list[dict], list[dict]]:
    """
    Retorna (filas, filtros). Cada fila es {"sub", "tags", "score"}; cada
    filtro {"key", "label", "count"} solo si alguna fila lo cumple.
    """
    criteria = []  # (clave, etiqueta, peso, ids que la cumplen)
    preferred_user = get_preferred_user()
    if preferred_user:
        ids = {id(r) for r in raw if (r.get("uploader_name") or "").lower() == preferred_user.lower()}
        criteria.append(("user", f"★ {preferred_user}", 4, ids))
    if release_type:
        criteria.append(("source", release_type, 3, {id(r) for r in filter_by_quality(raw, release_type)}))
    if resolution:
        criteria.append(("res", resolution, 2, {id(r) for r in filter_by_resolution(raw, resolution)}))
    for position, word in enumerate(get_preferred_words()):
        needle = word.lower()
        ids = {id(r) for r in raw if needle in (r.get("description") or "").lower()}
        criteria.append((f"word{position}", word, 3, ids))

    rows = []
    for item, sub in zip(raw, to_subtitle_results(raw, "all")):
        matched = [(key, label, weight) for key, label, weight, ids in criteria if id(item) in ids]
        rows.append({
            "sub": sub,
            "tags": [{"key": key, "label": label} for key, label, _ in matched],
            "keys": " ".join(key for key, _, _ in matched),
            "score": sum(weight for _, _, weight in matched),
        })
    rows.sort(key=lambda row: (-row["score"], -(row["sub"].downloads or 0)))

    filters = [
        {"key": key, "label": label, "count": len(ids)}
        for key, label, _, ids in criteria if ids
    ]
    return rows, filters
