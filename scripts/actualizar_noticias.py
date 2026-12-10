from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
import hashlib
import json
import re
import urllib.request
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent
ARCHIVO_SALIDA = REPO_ROOT / "noticias.json"
FALLBACK_IMG = "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=900&q=80"
MAX_NOTICIAS_POR_CATEGORIA = 5

FEEDS = {
    "Avances Tecnológicos": [
        "https://news.google.com/rss/search?q=avances+tecnologicos+ciencia&hl=es-419&gl=AR&ceid=AR:es-419",
    ],
    "Biotecnología": [
        "https://news.google.com/rss/search?q=biotecnologia+medicina+genetica&hl=es-419&gl=AR&ceid=AR:es-419",
    ],
    "Criptomonedas": [
        "https://es.cointelegraph.com/rss",
        "https://www.criptonoticias.com/feed/",
    ],
    "Nuevo Software": [
        "https://www.genbeta.com/feedburner.xml",
        "https://www.muylinux.com/feed/",
    ],
    "Nueva Tecnología": [
        "https://www.xataka.com/categoria/ordenadores/feed",
        "https://hardzone.es/feed/",
    ],
    "Datos Curiosos": [
        "https://news.google.com/rss/search?q=curiosidades+tecnologia+historia&hl=es-419&gl=AR&ceid=AR:es-419",
    ],
    "Juegos y Reseñas": [
        "https://news.google.com/rss/search?q=videojuegos+resena+analisis+guia&hl=es-419&gl=AR&ceid=AR:es-419",
    ],
}

GAME_GUIDES = [
    "Reseña y técnica para ganar: priorizá el control de recursos y la economía temprana antes de forzar peleas arriesgadas.",
    "Análisis y guía práctica: ajustá sensibilidad, audio direccional y mapa de teclas para reducir el tiempo de reacción.",
    "Reseña rápida: observá los patrones de enemigos y jefes en los primeros minutos para castigar aperturas previsibles.",
]


def limpiar_texto(texto_html: str, max_len: int = 260) -> str:
    if not texto_html:
        return ""
    sin_etiquetas = re.sub(r"<[^>]+>", " ", texto_html)
    limpio = re.sub(r"\s+", " ", unescape(sin_etiquetas)).strip()
    if len(limpio) > max_len:
        return limpio[: max_len - 3].rsplit(" ", 1)[0] + "..."
    return limpio


def url_segura(raw_url: str) -> str:
    if not raw_url or not isinstance(raw_url, str):
        return "https://alerizzo2403.github.io/"
    u = raw_url.strip()
    if u.startswith("https://"):
        return u
    if u.startswith("http://"):
        return "https://" + u[7:]
    return "https://alerizzo2403.github.io/"


def parsear_fecha(raw_date: str) -> datetime:
    if not raw_date:
        return datetime.now(timezone.utc)
    try:
        dt = parsedate_to_datetime(raw_date)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        try:
            return datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
        except Exception:
            return datetime.now(timezone.utc)


def extraer_imagen(item: ET.Element) -> str:
    for elem in item.iter():
        tag = elem.tag.lower()
        if tag.endswith(("content", "thumbnail", "enclosure")):
            url = elem.attrib.get("url", "")
            mime = elem.attrib.get("type", "")
            if url and (mime.startswith("image") or any(url.lower().endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp"))):
                return url_segura(url)
    return FALLBACK_IMG


def obtener_categoria(categoria: str, urls: list[str]) -> list[dict]:
    items_cat = []
    vistos = set()
    headers = {"User-Agent": "Mozilla/5.0 (compatible; TechPulseBot/1.0)"}

    for feed_url in urls:
        try:
            req = urllib.request.Request(feed_url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item"):
                titulo = limpiar_texto(item.findtext("title") or "", max_len=145)
                enlace = url_segura(item.findtext("link") or "")
                resumen = limpiar_texto(item.findtext("description") or "", max_len=320)
                dt = parsear_fecha(item.findtext("pubDate") or "")

                if not titulo or enlace in vistos:
                    continue
                vistos.add(enlace)

                fuente = feed_url.split("/")[2].replace("www.", "")
                if " - " in titulo:
                    izq, der = titulo.rsplit(" - ", 1)
                    if len(der) <= 40:
                        titulo = izq.strip()
                        fuente = der.strip()

                guia_extra = ""
                if categoria == "Juegos y Reseñas":
                    idx = int(hashlib.md5(titulo.encode("utf-8")).hexdigest(), 16) % len(GAME_GUIDES)
                    guia_extra = "\n\n" + GAME_GUIDES[idx]

                resumen_limpio = resumen or f"Novedad destacada en {categoria}."
                contenido_completo = resumen_limpio + guia_extra

                items_cat.append({
                    "id": hashlib.sha256(enlace.encode("utf-8")).hexdigest()[:12],
                    "categoria": categoria,
                    "titulo": titulo,
                    "resumen": resumen_limpio,
                    "contenido": contenido_completo,
                    "fuente": fuente,
                    "url": enlace,
                    "url_original": enlace,
                    "imagen": extraer_imagen(item),
                    "fecha": dt.strftime("%Y-%m-%d %H:%M"),
                    "timestamp": int(dt.timestamp()),
                })
        except Exception as exc:
            print(f"[AVISO] Error en {feed_url} ({categoria}): {exc}")

    items_cat.sort(key=lambda x: x["timestamp"], reverse=True)
    return items_cat[:MAX_NOTICIAS_POR_CATEGORIA]


def cargar_anteriores() -> list[dict]:
    if not ARCHIVO_SALIDA.exists():
        return []
    try:
        data = json.loads(ARCHIVO_SALIDA.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("noticias"), list):
            return data["noticias"]
    except Exception as exc:
        print(f"[AVISO] No se pudo leer noticias.json previo: {exc}")
    return []


def main() -> None:
    todas = []
    for cat, urls in FEEDS.items():
        todas.extend(obtener_categoria(cat, urls))

    if not todas:
        todas = cargar_anteriores()

    todas.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
    salida = {
        "ultima_actualizacion": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "total": len(todas),
        "noticias": todas,
    }

    ARCHIVO_SALIDA.write_text(
        json.dumps(salida, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[OK] {len(todas)} noticias guardadas en {ARCHIVO_SALIDA}")


if __name__ == "__main__":
    main()
