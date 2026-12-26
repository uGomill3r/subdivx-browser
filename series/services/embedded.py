"""
Extracción de subtítulos embebidos (ASS, SRT, etc.) a archivos `.srt` externos.

Todo es a demanda: la detección (`ffprobe`) analiza un solo video de la carpeta
y la extracción (`ffmpeg`) corre en un hilo en segundo plano, un archivo a la
vez y con prioridad baja, porque tiene que leer el video completo.

El estado del trabajo vive en memoria: requiere un único proceso de Gunicorn.
"""
import json
import logging
import os
import re
import subprocess
import tempfile
import threading

from django.conf import settings

logger = logging.getLogger(__name__)

TEXT_CODECS = {"ass", "ssa", "subrip", "srt", "mov_text", "webvtt", "text"}

# Código ISO 639-2 del contenedor → sufijo del archivo de subtítulo.
_LANGUAGE_SUFFIXES = {
    "spa": "es", "eng": "en", "por": "pt", "fre": "fr", "fra": "fr",
    "ger": "de", "deu": "de", "ita": "it",
}

_PROBE_TIMEOUT = 25          # menor que el timeout por defecto de Gunicorn (30 s)
_EXTRACT_TIMEOUT = 30 * 60

_job_lock = threading.Lock()
_job = {"running": False, "path": "", "total": 0, "done": 0, "current": "", "results": []}


class EmbeddedSubtitleError(Exception):
    """Error con un mensaje apto para mostrar al usuario."""


def list_videos(folder: str) -> list[str]:
    return sorted(
        entry for entry in os.listdir(folder)
        if not entry.startswith(".")
        and os.path.splitext(entry)[1].lower() in settings.SERIES_VIDEO_EXTENSIONS
        and os.path.isfile(os.path.join(folder, entry))
    )


def probe_tracks(video_path: str) -> list[dict]:
    """Pistas de subtítulo embebidas de `video_path`. Solo lee la cabecera."""
    command = [
        "ffprobe", "-v", "error", "-select_streams", "s",
        "-show_entries", "stream=index,codec_name:stream_tags=language,title:stream_disposition=forced",
        "-of", "json", f"file:{video_path}",
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=_PROBE_TIMEOUT, check=True)
        streams = json.loads(result.stdout).get("streams", [])
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as e:
        logger.error("ffprobe falló en '%s': %s", video_path, e)
        raise EmbeddedSubtitleError("No se pudo analizar el video.") from e

    tracks = []
    for stream in streams:
        tags = stream.get("tags", {})
        codec = stream.get("codec_name", "")
        tracks.append({
            "index": stream["index"],
            "codec": codec,
            "language": tags.get("language", "").lower(),
            "title": tags.get("title", ""),
            "forced": bool(stream.get("disposition", {}).get("forced")),
            "text": codec in TEXT_CODECS,
        })
    return tracks


def default_track(tracks: list[dict]) -> int | None:
    """Índice de la pista a preseleccionar: español latino si se puede reconocer."""
    spanish = [t for t in tracks if t["text"] and t["language"] in ("spa", "es")]
    if not spanish:
        return None

    def rank(track):
        title = track["title"].lower()
        forced = track["forced"] or "forced" in title or "forzado" in title
        latin = "latin" in title
        european = any(word in title for word in ("europ", "españa", "spain", "castell"))
        return (forced, not latin, european, track["index"])

    return min(spanish, key=rank)["index"]


def match_track(tracks: list[dict], wanted: dict) -> dict | None:
    """
    Busca en otro video la pista equivalente a `wanted`. El índice puede variar
    entre episodios, así que mandan el idioma y el título.
    """
    candidates = [
        t for t in tracks
        if t["text"] and t["language"] == wanted["language"] and t["forced"] == wanted["forced"]
    ]
    same_title = [t for t in candidates if t["title"] == wanted["title"]]
    for group in (same_title, candidates):
        for track in group:
            if track["index"] == wanted["index"]:
                return track
        if len(group) == 1:
            return group[0]
    return None


def output_name(video_name: str, language: str) -> str:
    suffix = _LANGUAGE_SUFFIXES.get(language, language if language.isalpha() else "es")
    return f"{os.path.splitext(video_name)[0]}.{suffix}.srt"


def _strip_styles(text: str) -> str:
    """Quita fuente, color y posición para que manden los ajustes del reproductor."""
    text = re.sub(r"</?font[^>]*>", "", text)
    return re.sub(r"\{\\[^}]*\}", "", text)


def _extract(video_path: str, stream_index: int, dest_path: str) -> None:
    """Escribe en un temporal oculto y lo publica sin sobrescribir `dest_path`."""
    fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(dest_path), prefix=".embedded-", suffix=".part")
    os.close(fd)
    try:
        subprocess.run(
            [
                "nice", "-n", "19", "ffmpeg", "-nostdin", "-v", "error", "-y",
                "-i", f"file:{video_path}", "-map", f"0:{stream_index}",
                "-c:s", "srt", "-f", "srt", f"file:{tmp_path}",
            ],
            capture_output=True, timeout=_EXTRACT_TIMEOUT, check=True,
        )
        with open(tmp_path, encoding="utf-8", errors="replace") as f:
            content = _strip_styles(f.read())
        if "-->" not in content:
            raise EmbeddedSubtitleError("La pista no tiene diálogos.")
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(content)
        os.chmod(tmp_path, 0o664)
        os.link(tmp_path, dest_path)  # falla si el destino ya existe
    finally:
        os.unlink(tmp_path)


def _process_video(folder: str, video: str, wanted: dict) -> tuple[str, str]:
    """Retorna (estado, mensaje) con estado "ok", "skipped" o "error"."""
    name = output_name(video, wanted["language"])
    dest_path = os.path.join(folder, name)
    if os.path.exists(dest_path):
        return "skipped", f"Ya existe {name}"

    video_path = os.path.join(folder, video)
    try:
        track = match_track(probe_tracks(video_path), wanted)
        if track is None:
            return "error", "No tiene una pista equivalente"
        _extract(video_path, track["index"], dest_path)
    except EmbeddedSubtitleError as e:
        return "error", str(e)
    except (OSError, subprocess.SubprocessError) as e:
        logger.error("Error al extraer de '%s': %s %s", video_path, e, getattr(e, "stderr", ""))
        return "error", "Falló la extracción"
    return "ok", name


def _run_job(folder: str, videos: list[str], wanted: dict) -> None:
    try:
        for video in videos:
            with _job_lock:
                _job["current"] = video
            try:
                status, message = _process_video(folder, video, wanted)
            except Exception:
                logger.exception("Error inesperado con '%s'", video)
                status, message = "error", "Error inesperado"
            logger.info("Subtítulo embebido — '%s': %s (%s)", video, status, message)
            with _job_lock:
                _job["results"].append({"file": video, "status": status, "message": message})
                _job["done"] += 1
    finally:
        with _job_lock:
            _job["running"] = False
            _job["current"] = ""


def start_job(folder: str, reference: str, stream_index: int) -> int:
    """
    Lanza la extracción en toda la carpeta de la pista equivalente a
    `stream_index` del video `reference`. Retorna la cantidad de videos.
    `folder` debe ser una ruta ya validada (ver renamer.resolve_safe_path).
    """
    videos = list_videos(folder)
    if reference not in videos:
        raise EmbeddedSubtitleError("El video analizado ya no está en la carpeta.")

    tracks = probe_tracks(os.path.join(folder, reference))
    wanted = next((t for t in tracks if t["index"] == stream_index and t["text"]), None)
    if wanted is None:
        raise EmbeddedSubtitleError("La pista elegida no es un subtítulo de texto.")

    with _job_lock:
        if _job["running"]:
            raise EmbeddedSubtitleError("Ya hay una extracción en curso.")
        _job.update(running=True, path=folder, total=len(videos), done=0, current="", results=[])

    threading.Thread(target=_run_job, args=(folder, videos, wanted), daemon=True).start()
    return len(videos)


def job_status() -> dict:
    with _job_lock:
        return {**_job, "results": list(_job["results"])}
