"""Regenera las tarjetas de proyectos de index.html a partir de los repos públicos de GitHub.

- Los textos escritos a mano viven en data/proyectos.json y tienen prioridad.
- Los repos nuevos aparecen solos, con su descripción (o el primer párrafo del README).
- Solo usa la biblioteca estándar.
"""
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

USUARIO = "FranciscoZ360"
RAIZ = Path(__file__).resolve().parent.parent
INICIO, FIN = "<!-- PROYECTOS:INICIO -->", "<!-- PROYECTOS:FIN -->"
MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()


def pedir(ruta, crudo=False):
    """GET a la API de GitHub. Devuelve None si no existe (404); otros errores detienen el script."""
    cab = {"User-Agent": "portfolio-actualizador",
           "Accept": "application/vnd.github.raw" if crudo else "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        cab["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    try:
        with urllib.request.urlopen(urllib.request.Request("https://api.github.com" + ruta, headers=cab), timeout=30) as r:
            datos = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    return datos if crudo else json.loads(datos)


def repos():
    todos, pagina = [], 1
    while True:
        lote = pedir(f"/users/{USUARIO}/repos?per_page=100&page={pagina}&type=owner")
        todos += lote
        if len(lote) < 100:
            return todos
        pagina += 1


def resumen_readme(nombre):
    texto = pedir(f"/repos/{USUARIO}/{nombre}/readme", crudo=True) or ""
    texto = re.sub(r"```.*?```|<!--.*?-->", "", texto, flags=re.S)
    for bloque in re.split(r"\n\s*\n", texto.replace("\r", "")):
        bloque = bloque.strip()
        if not bloque or bloque[0] in "#|>!<-*[=":
            continue
        bloque = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", bloque)
        bloque = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", bloque)
        bloque = " ".join(re.sub(r"[*`_]", "", bloque).split())
        if len(bloque) > 20:
            return bloque if len(bloque) <= 220 else bloque[:217].rsplit(" ", 1)[0] + "…"
    return ""


def categoria(lenguaje):
    if lenguaje == "Python":
        return "python"
    if lenguaje in ("Kotlin", "Java"):
        return "android"
    if lenguaje in ("JavaScript", "TypeScript", "HTML", "CSS", "PHP", "Vue", "Svelte", "Astro"):
        return "web"
    return "otros"


def portada(nombre, lenguaje):
    """Imagen SVG para los proyectos que todavía no tienen una propia."""
    ruta = RAIZ / "assets" / "auto" / (re.sub(r"[^A-Za-z0-9._-]", "_", nombre) + ".svg")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    titulo = html.escape(nombre if len(nombre) <= 28 else nombre[:27] + "…")
    ruta.write_text(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 450'>"
        "<rect width='800' height='450' fill='#0b0e14'/>"
        "<rect x='60' y='60' width='14' height='14' fill='#38bdf8'/><rect x='82' y='60' width='14' height='14' fill='#a78bfa'/>"
        f"<text x='400' y='230' font-family='monospace' font-size='42' font-weight='700' fill='#e6eaf2' text-anchor='middle'>{titulo}</text>"
        f"<text x='400' y='285' font-family='monospace' font-size='24' fill='#38bdf8' text-anchor='middle'>{html.escape(lenguaje or 'Proyecto')}</text>"
        "</svg>\n", encoding="utf-8", newline="\n")
    return "assets/auto/" + ruta.name


def tarjeta(repo, extra):
    nombre = repo["name"]
    lenguaje = repo.get("language")
    titulo = extra.get("titulo") or re.sub(r"[-_]+", " ", nombre).strip()
    desc = (extra.get("descripcion") or repo.get("description")
            or resumen_readme(nombre) or "Proyecto en desarrollo.")
    etiqueta = extra.get("etiqueta") or lenguaje or "Proyecto"
    cat = extra.get("categoria") or categoria(lenguaje)
    imagen = extra.get("imagen") or portada(nombre, lenguaje)
    alt = extra.get("alt") or f"Portada del proyecto {titulo}"
    fecha = repo["pushed_at"]
    actualizado = f"{MESES[int(fecha[5:7]) - 1]} {fecha[:4]}"

    enlaces = []
    demo = (repo.get("homepage") or "").strip()
    if not demo and repo.get("has_pages"):
        demo = f"https://{USUARIO.lower()}.github.io/{nombre}/"
    if demo.startswith("https://"):
        enlaces.append((demo, "Demo en vivo"))
    version = pedir(f"/repos/{USUARIO}/{nombre}/releases/latest")
    archivos = [a["name"].lower() for a in (version or {}).get("assets", [])]
    apk = any(n.endswith(".apk") for n in archivos)
    exe = any(n.endswith(".exe") for n in archivos)
    if apk or exe:
        texto = "Descargar (Android / Windows)" if apk and exe else "Descargar APK" if apk else "Descargar para Windows"
        enlaces.append((repo["html_url"] + "/releases/latest", texto))
    enlaces.append((repo["html_url"], "Código"))

    e = html.escape
    links = "\n".join(
        f'              <a href="{e(u)}" target="_blank" rel="noopener">{t} ↗</a>' for u, t in enlaces)
    return f'''        <article class="card" data-c="{e(cat)}">
          <img class="thumb" src="{e(imagen)}" width="800" height="450" loading="lazy" alt="{e(alt)}">
          <div class="body">
            <span class="tag">{e(etiqueta)}</span>
            <h3>{e(titulo)}</h3>
            <p>{e(desc)}</p>
            <small class="upd">Actualizado: {actualizado}</small>
            <div class="links">
{links}
            </div>
          </div>
        </article>'''


def tarjeta_privada(p):
    """Tarjeta escrita a mano para un proyecto privado: sin consultas a la API ni enlace al código."""
    e = html.escape
    return f'''        <article class="card" data-c="{e(p["categoria"])}">
          <img class="thumb" src="{e(p["imagen"])}" width="800" height="450" loading="lazy" alt="{e(p["alt"])}">
          <div class="body">
            <span class="tag">{e(p["etiqueta"])}</span>
            <h3>{e(p["titulo"])}</h3>
            <p>{e(p["descripcion"])}</p>
            <small class="upd">Proyecto privado</small>
          </div>
        </article>'''


def main():
    cfg = json.loads((RAIZ / "data" / "proyectos.json").read_text(encoding="utf-8"))
    ocultos = set(cfg["ocultar"])
    visibles = [r for r in repos()
                if not r["fork"] and not r["private"] and not r["archived"] and r["name"] not in ocultos]
    if not visibles:
        sys.exit("La API no devolvió proyectos; no se modifica nada.")
    visibles.sort(key=lambda r: r["pushed_at"], reverse=True)   # lo más reciente primero

    indice = RAIZ / "index.html"
    pagina = indice.read_text(encoding="utf-8")
    if INICIO not in pagina or FIN not in pagina:
        sys.exit("Faltan las marcas PROYECTOS en index.html.")
    antes, resto = pagina.split(INICIO, 1)
    despues = resto.split(FIN, 1)[1]
    tarjetas = "\n\n".join([tarjeta(r, cfg["proyectos"].get(r["name"], {})) for r in visibles]
                          + [tarjeta_privada(p) for p in cfg.get("privados", [])])
    nueva = f"{antes}{INICIO}\n{tarjetas}\n        {FIN}{despues}"
    if nueva != pagina:
        indice.write_text(nueva, encoding="utf-8", newline="\n")
        print(f"index.html actualizado: {len(visibles)} proyectos.")
    else:
        print("Sin cambios.")


if __name__ == "__main__":
    main()
