"""
Lectura de nombres de carpetas y archivos, con puntos o espacios:
"Título (año) [1080p] [YTS]" o "Titulo.de.la.Pelicula.2024.1080p.WEBRip.x264".
"""
import datetime
import re

_YEAR = re.compile(r"(?<![\w])[\(\[]?((?:19|20)\d{2})[\)\]]?(?![\w])")
_SEASON = re.compile(r"\b(?:S\d{1,2}(?:E\d{1,3})?|Season\W*\d+|Temporada\W*\d+)\b", re.IGNORECASE)
_FIRST_TAG = re.compile(
    r"[\(\[]?\b(?:480p|720p|1080p|2160p|BluRay|Blu-ray|BRRip|BDRip|WEBRip|WEB-DL|WEB|HDTV|COMPLETE|REMASTERED|PROPER|REPACK)\b",
    re.IGNORECASE,
)
_SOURCES = (
    ("WEB-DL", r"web[ ._-]?dl"),
    ("WEBRip", r"web[ ._-]?rip"),
    ("BluRay", r"blu[ ._-]?ray|bdrip|brrip"),
    ("HDTV", r"hdtv"),
)


def clean_name(name: str) -> str:
    """Separadores de nombre de archivo (puntos, guiones bajos) a espacios."""
    return re.sub(r"\s+", " ", re.sub(r"[._]+", " ", name)).strip()


def is_series_name(name: str) -> bool:
    return bool(_SEASON.search(clean_name(name)))


def parse_release_name(name: str) -> dict:
    """
    Retorna {"title", "year"} (año "" si no hay). El año es el último número
    plausible que no abra el nombre: "1917 (2019)" → "1917", 2019.
    """
    text = clean_name(name)
    latest = datetime.date.today().year + 1
    years = [m for m in _YEAR.finditer(text) if m.start() > 0 and int(m.group(1)) <= latest]

    if years:
        year, cut = years[-1].group(1), years[-1].start()
    else:
        tag = _FIRST_TAG.search(text)
        year, cut = "", tag.start() if tag and tag.start() > 0 else len(text)

    title = text[:cut].strip(" -([")
    return {"title": title or text, "year": year}


def detect_release(filename: str) -> tuple[str, str]:
    """(formato, resolución) presentes en el nombre; "" si no figuran."""
    source = next((n for n, p in _SOURCES if re.search(rf"(?<![a-z])(?:{p})(?![a-z])", filename, re.IGNORECASE)), "")
    resolution = re.search(r"(?<!\d)(720p|1080p|2160p)(?![a-z0-9])", filename, re.IGNORECASE)
    return source, resolution.group(1).lower() if resolution else ""
