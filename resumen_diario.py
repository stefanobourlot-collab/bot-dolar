"""Publica en X el resumen diario del panel, con un gráfico de 30 días.

Lee https://cotizaargentina.com/datos.json (lo genera el pipeline del panel),
así que el bot solo publica un texto de IA si ya fue aprobado por el evaluador.
Variables de entorno:
  X_API_KEY, X_API_SECRET, X_ACCESS_TOKEN, X_ACCESS_TOKEN_SECRET  (claves del bot)
  DRY_RUN=1          genera el gráfico y muestra el texto, pero no publica
  DATOS_ARCHIVO=...  lee un datos.json local en vez de la web (para pruebas)
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

SITIO = "cotizaargentina.com"
URL_DATOS = os.environ.get("URL_DATOS", f"https://{SITIO}/datos.json")
MAX_TWEET = 280
EDAD_MAXIMA_HORAS = 12
UA = f"Mozilla/5.0 (compatible; dolarbot/1.0; +https://{SITIO})"


def cargar_datos():
    archivo = os.environ.get("DATOS_ARCHIVO")
    if archivo:
        with open(archivo, encoding="utf-8") as f:
            return json.load(f)
    req = urllib.request.Request(f"{URL_DATOS}?t={int(time.time())}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def es_reciente(datos):
    actualizado = datetime.fromisoformat(datos["actualizado"])
    horas = (datetime.now(timezone.utc) - actualizado).total_seconds() / 3600
    return horas <= EDAD_MAXIMA_HORAS


def fmt(n):
    return "$" + f"{n:,.0f}".replace(",", ".")


def armar_texto(datos):
    """Usa el resumen de IA (ya aprobado) si entra en un tweet; si no, un texto con los números."""
    d = datos["datos"]
    resumen = datos.get("resumen_ia")
    enlace = f"\n\n{SITIO}"
    if resumen and len(resumen) + len(enlace) <= MAX_TWEET:
        return resumen + enlace
    return (
        "📊 Cierre del día\n"
        f"Oficial {fmt(d['oficial'])} · Blue {fmt(d['blue'])}\n"
        f"MEP {fmt(d['mep'])} · CCL {fmt(d['ccl'])}\n"
        f"Riesgo país: {d['riesgo_pais']} pts{enlace}"
    )


def hacer_grafico(datos, ruta):
    """Dibuja dólar (oficial, blue, MEP) y riesgo país. Devuelve False si no hay datos."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    h = datos.get("historico") or {}
    if not any(len(h.get(k, [])) > 1 for k in ("oficial", "blue", "mep", "riesgo_pais")):
        return False

    def xy(serie):
        return [datetime.fromisoformat(f) for f, _ in serie], [v for _, v in serie]

    fondo, panel, texto, tenue = "#0b0f14", "#121922", "#e6edf3", "#8b98a5"
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5.6), dpi=130, gridspec_kw={"height_ratios": [3, 2]})
    fig.patch.set_facecolor(fondo)

    for clave, etiqueta, color in (("oficial", "Oficial", "#f5a524"), ("blue", "Blue", "#2ecc71"), ("mep", "MEP", "#4aa3ff")):
        if len(h.get(clave, [])) > 1:
            x, y = xy(h[clave])
            a1.plot(x, y, label=etiqueta, color=color, linewidth=2)
    a1.set_title("Dólar · últimos 30 días", color=texto, loc="left", fontsize=11)
    a1.legend(facecolor=panel, edgecolor="none", labelcolor=texto, fontsize=8, loc="upper left")

    if len(h.get("riesgo_pais", [])) > 1:
        x, y = xy(h["riesgo_pais"])
        a2.plot(x, y, color="#ff7a59", linewidth=2)
    a2.set_title("Riesgo país (pts)", color=texto, loc="left", fontsize=11)

    for ax in (a1, a2):
        ax.set_facecolor(panel)
        ax.tick_params(colors=tenue, labelsize=8)
        ax.grid(alpha=0.15)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
        for lado in ax.spines.values():
            lado.set_visible(False)

    fig.text(0.99, 0.01, SITIO, color=tenue, fontsize=8, ha="right")
    fig.tight_layout()
    fig.savefig(ruta, facecolor=fig.get_facecolor())
    plt.close(fig)
    return True


def publicar(texto, ruta_imagen):
    import tweepy

    k, s = os.environ["X_API_KEY"], os.environ["X_API_SECRET"]
    t, ts = os.environ["X_ACCESS_TOKEN"], os.environ["X_ACCESS_TOKEN_SECRET"]
    client = tweepy.Client(consumer_key=k, consumer_secret=s, access_token=t, access_token_secret=ts)
    media_ids = None
    if ruta_imagen:
        try:
            api = tweepy.API(tweepy.OAuth1UserHandler(k, s, t, ts))
            media_ids = [api.media_upload(filename=ruta_imagen).media_id]
        except Exception as e:  # si el plan no permite imágenes, se publica solo el texto
            print("No se pudo subir la imagen, publico solo texto:", e)
    r = client.create_tweet(text=texto, media_ids=media_ids)
    print("Publicado:", r.data)


def main():
    datos = cargar_datos()
    if not es_reciente(datos):
        print(f"datos.json tiene más de {EDAD_MAXIMA_HORAS} horas: no publico para no mostrar datos viejos.")
        return
    texto = armar_texto(datos)
    ruta = "grafico.png"
    hay_imagen = hacer_grafico(datos, ruta)
    if os.environ.get("DRY_RUN"):
        print("--- DRY RUN: no se publica ---\n" + texto + f"\n({len(texto)} caracteres, imagen: {hay_imagen})")
        return
    publicar(texto, ruta if hay_imagen else None)


if __name__ == "__main__":
    main()
