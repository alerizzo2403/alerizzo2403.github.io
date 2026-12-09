import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape

FEEDS = {
    "Hardware": [
        "https://www.xataka.com/categoria/ordenadores/feed",
        "https://hardzone.es/feed/",
    ],
    "Software": [
        "https://www.genbeta.com/feedburner.xml",
        "https://www.muylinux.com/feed/",
    ],
    "Cripto": [
        "https://es.cointelegraph.com/rss",
        "https://www.criptonoticias.com/feed/",
    ],
}

MAX_NOTICIAS_POR_CATEGORIA = 6
ARCHIVO_SALIDA = "noticias.json"


def limpiar_texto(texto_html: str, max_len: int = 240) -> str:
    if not texto_html:
        return ""
    sin_etiquetas = re.sub(r"<[^>]+>", " ", texto_html)
    limpio = re.sub(r"\s+", " ", unescape(sin_etiquetas)).strip()
    if len(limpio) > max_len:
        return limpio[: max_len - 3].rsplit(" ", 1)[0] + "..."
    return limpio


def parsear_fecha(fecha_str: str) -> datetime:
    if not fecha_str:
        return datetime.now(timezone.utc)
    try:
        dt = parsedate_to_datetime(fecha_str)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        try:
            return datetime.fromisoformat(fecha_str.replace("Z", "+00:00"))
        except Exception:
            return datetime.now(timezone.utc)


def extraer_imagen(item: ET.Element) -> str:
    for elem in item.iter():
        tag = elem.tag.lower()
        if tag.endswith("content") or tag.endswith("thumbnail") or tag.endswith("enclosure"):
            url = elem.attrib.get("url", "")
            tipo = elem.attrib.get("type", "")
            if url and (tipo.startswith("image") or any(url.lower().endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp"))):
                return url
    return "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=800&q=80"


def obtener_feed(url: str, categoria: str) -> list[dict]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "TechPulseBot/1.0"},
    )
    noticias = []
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        items = root.findall(".//item")

        for item in items:
            titulo = limpiar_texto(item.findtext("title") or "", max_len=140)
            enlace = (item.findtext("link") or "").strip()
            descripcion = limpiar_texto(item.findtext("description") or "", max_len=260)
            fecha_raw = item.findtext("pubDate") or ""
            fecha_dt = parsear_fecha(fecha_raw)

            if not titulo or not enlace:
                continue

            noticias.append(
                {
                    "id": abs(hash(enlace)),
                    "categoria": categoria,
                    "titulo": titulo,
                    "resumen": descripcion or "Haz clic para leer el resumen completo de esta novedad tecnológica.",
                    "fuente": url.split("/")[2].replace("www.", ""),
                    "url_original": enlace,
                    "imagen": extraer_imagen(item),
                    "fecha": fecha_dt.strftime("%Y-%m-%d %H:%M"),
                    "timestamp": int(fecha_dt.timestamp()),
                }
            )
    except Exception as e:
        print(f"[AVISO] No se pudo leer {url}: {e}")
    return noticias


def main():
    todas = []
    urls_vistas = set()

    for categoria, lista_urls in FEEDS.items():
        articulos_cat = []
        for url in lista_urls:
            for art in obtener_feed(url, categoria):
                if art["url_original"] not in urls_vistas:
                    urls_vistas.add(art["url_original"])
                    articulos_cat.append(art)

        articulos_cat.sort(key=lambda x: x["timestamp"], reverse=True)
        todas.extend(articulos_cat[:MAX_NOTICIAS_POR_CATEGORIA])

    todas.sort(key=lambda x: x["timestamp"], reverse=True)

    salida = {
        "ultima_actualizacion": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "total": len(todas),
        "noticias": todas,
    }

    with open(ARCHIVO_SALIDA, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)

    print(f"Actualización completada: {len(todas)} noticias guardadas en {ARCHIVO_SALIDA}.")


if __name__ == "__main__":
    main()
