"""Dibuja la ciudad y las estadísticas del perfil en assets/*.svg con datos públicos de GitHub.

Cada edificio es una imagen aparte, porque GitHub solo permite un enlace por imagen; el script
reescribe esos enlaces y la línea de Lenguajes en README.md, entre marcas <!-- nombre --> y <!-- /nombre -->.

Uso: GITHUB_TOKEN=... python generar.py
"""
import base64
import json
import math
import os
import re
import urllib.request
from html import escape
from pathlib import Path

USUARIO = "nbch0203"
README = Path(__file__).parent / "README.md"
ASSETS = Path(__file__).parent / "assets"
# No cuentan como lenguajes de programación en el reparto
IGNORADOS = {"HTML", "CSS", "SCSS", "Shell", "Batchfile", "Dockerfile", "PowerShell", "Makefile"}
LENGUAJES_FIJOS = ["SQL", "Bash"]  # GitHub no los detecta en los repos o no se cuentan
EN_WEB = {"Vue", "Astro"}  # GitHub los da como lenguajes, pero ya están en "Web y backend"
MAX_EDIFICIOS = 9  # los que caben a lo ancho

CONSULTA = """query($login:String!){user(login:$login){
  contributionsCollection{contributionCalendar{totalContributions}}
  repositories(first:100,privacy:PUBLIC,isFork:false,ownerAffiliations:OWNER,orderBy:{field:CREATED_AT,direction:ASC}){
    nodes{name languages(first:20){edges{size node{name color}}}}}}}"""

CLARO = dict(cielo1="#7dbde8", cielo2="#b9dcee", cielo3="#fbe6c0", astro="#ffc531", letras="#14224a", sub="#14224a",
             edificio="#1c2b52", rotulo="#f0f2ff", rotulo2="#b9c4e6",
             panel="#eaf3f9", texto="#14224a", tenue="#4a5878", vacia="#cddbe8")
OSCURO = dict(cielo1="#0e1638", cielo2="#3a3271", cielo3="#c8648a", astro="#f6edd2", letras="#ffd88a", sub="#e6e4f7",
              edificio="#0a1026", rotulo="#f0f2ff", rotulo2="#a9b4d9",
              panel="#0e1638", texto="#f0f2ff", tenue="#a9b4d9", vacia="#232d55")
T = {clave: f"var(--{clave})" for clave in CLARO}  # cada SVG lleva los dos temas y el navegador elige


def variables(tema):
    return ":root{" + ";".join(f"--{k}:{v}" for k, v in tema.items()) + "}"


LETRAS = {
    "N": "10001 11001 11001 10101 10011 10011 10001", "I": "11111 00100 00100 00100 00100 00100 11111",
    "X": "10001 10001 01010 00100 01010 10001 10001", "O": "01110 10001 10001 10001 10001 10001 01110",
    "C": "01110 10001 10000 10000 10000 10001 01110", "R": "11110 10001 10001 11110 10100 10010 10001",
    "U": "10001 10001 10001 10001 10001 10001 01110", "Z": "11111 00001 00010 00100 01000 10000 11111",
}


def pedir_datos():
    peticion = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": CONSULTA, "variables": {"login": USUARIO}}).encode(),
        {"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(peticion, timeout=30) as respuesta:
        datos = json.load(respuesta)
    if datos.get("errors"):
        raise SystemExit(f"GitHub devolvió un error: {datos['errors']}")
    return datos["data"]["user"]


def proyectos_con_codigo(usuario):
    proyectos = []
    for repo in usuario["repositories"]["nodes"]:
        if repo["name"] == USUARIO:  # este mismo repo no es un proyecto
            continue
        lenguajes = {a["node"]["name"]: (a["size"], a["node"]["color"] or "#8b949e")
                     for a in repo["languages"]["edges"] if a["node"]["name"] not in IGNORADOS}
        if lenguajes:
            proyectos.append((repo["name"], lenguajes))
    return proyectos


def repartir(pesos, total):
    """Reparte `total` ventanas en proporción a los pesos; la suma siempre es exacta."""
    suma = sum(pesos.values())
    exacto = {k: v * total / suma for k, v in pesos.items()}
    reparto = {k: int(v) for k, v in exacto.items()}
    restos = sorted(exacto, key=lambda k: exacto[k] - reparto[k], reverse=True)
    for k in restos[:total - sum(reparto.values())]:
        reparto[k] += 1
    return reparto


def media_por_proyecto(proyectos):
    """Cada proyecto pesa lo mismo, para que un repo enorme no tape a los demás."""
    media = {}
    for _, lenguajes in proyectos:
        suma = sum(t for t, _ in lenguajes.values())
        for nombre, (tam, _) in lenguajes.items():
            media[nombre] = media.get(nombre, 0) + tam / suma / len(proyectos)
    return sorted(media.items(), key=lambda x: -x[1])


def en_lineas(nombre, ancho=12):
    lineas = [""]
    for palabra in re.split(r"[-_ ]+", nombre):
        if lineas[-1] and len(lineas[-1]) + 1 + len(palabra) > ancho:
            lineas.append("")
        lineas[-1] = f"{lineas[-1]} {palabra}".strip()
    return [l if len(l) <= ancho + 1 else l[:ancho] + "…" for l in lineas[:2]]


def rect(x, y, w, h, color, extra=""):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{color}"{extra}/>'


def texto(x, y, contenido, color, tam, ancla="start"):
    return f'<text x="{x:g}" y="{y:g}" fill="{color}" font-size="{tam}" text-anchor="{ancla}">{escape(contenido)}</text>'


def svg(ancho, alto, titulo, cuerpo, x=0, y=0):
    fuente = base64.b64encode((ASSETS / "fuente.woff").read_bytes()).decode()
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x:g} {y:g} {ancho:g} {alto:g}" width="{ancho:g}" height="{alto:g}" role="img" aria-label="{escape(titulo)}">
<style>@font-face{{font-family:C;src:url(data:font/woff;base64,{fuente})}}
{variables(CLARO)}@media(prefers-color-scheme:dark){{{variables(OSCURO)}}}
text{{font-family:C,Consolas,monospace}}
.v{{animation:luz .5s both}}@keyframes luz{{from{{opacity:0}}}}
@media(prefers-reduced-motion:reduce){{.v{{animation:none}}}}</style>
{chr(10).join(cuerpo)}
</svg>
"""


def ciudad(proyectos):
    """Devuelve {archivo: svg}. Las piezas comparten coordenadas y cada una recorta su trozo con viewBox.

    El margen entre piezas es intencionado (cristales de un ventanal): pegadas, el navegador
    las coloca en fracciones de píxel y se ven líneas irregulares.
    """
    ancho, alto, suelo, corte = 840, 400, 332, 148
    def fondo(x, y, w, h):
        return [f'<defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="0" y2="{alto}"><stop stop-color="{T["cielo1"]}"/>'
                f'<stop offset=".55" stop-color="{T["cielo2"]}"/><stop offset="1" stop-color="{T["cielo3"]}"/></linearGradient>'
                f'<clipPath id="b"><rect x="{x + 2:g}" y="{y + 2:g}" width="{w - 4:g}" height="{h - 4:g}" rx="6"/></clipPath></defs>',
                '<g clip-path="url(#b)">', rect(0, 0, ancho, alto, "url(#g)"), rect(0, suelo, ancho, alto - suelo, T["edificio"])]

    c = [*fondo(0, 0, ancho, corte), f'<circle cx="752" cy="72" r="34" fill="{T["astro"]}"/>']
    for i, letra in enumerate("NIXON CRUZ"):
        for fila, bits in enumerate(LETRAS.get(letra, "").split()):
            c += [rect(32 + (i * 6 + col) * 9, 36 + fila * 9, 7.5, 7.5, T["letras"]) for col, b in enumerate(bits) if b == "1"]
    c += [texto(32, 128, "Apps móviles, web y de escritorio, desde Madrid", T["sub"], 17), "</g>"]
    piezas = {"cielo.svg": svg(ancho, corte, "Nixon Cruz", c)}
    hueco = ancho / len(proyectos)
    for i, (nombre, lenguajes) in enumerate(proyectos):
        pesos = {k: v[0] for k, v in lenguajes.items()}
        filas = max(3, min(12, round(3 + (math.log2(sum(pesos.values())) - 14) * .9)))
        centro = hueco * (i + .5)
        x, y = centro - 30, suelo - filas * 13 - 8
        c = [*fondo(hueco * i, corte, hueco, alto - corte), rect(x, y, 60, suelo - y, T["edificio"])]
        if filas > 8:
            c.append(rect(centro - 1, y - 16, 2, 16, T["edificio"]))
        reparto = repartir(pesos, filas * 4)
        colores = [lenguajes[k][1] for k in sorted(reparto, key=lambda k: -pesos[k]) for _ in range(reparto[k])]
        for n, color in enumerate(colores):
            c.append(rect(x + 6 + n % 4 * 13, suelo - 13 - n // 4 * 13, 9, 9, color,
                          f' class="v" style="animation-delay:{n * .025 + i * .08:.2f}s"'))
        lineas = en_lineas(nombre)
        for j, linea in enumerate(lineas):
            c.append(texto(centro, 352 + j * 14, linea, T["rotulo"], 11, "middle"))
        c += [texto(centro, 352 + len(lineas) * 14 + 2, max(pesos, key=pesos.get), T["rotulo2"], 10.5, "middle"), "</g>"]
        piezas[f"edificio-{i + 1}.svg"] = svg(hueco, alto - corte, nombre, c, hueco * i, corte)
    return piezas


def resumen(nombre, lenguajes):
    reparto = repartir({k: v[0] for k, v in lenguajes.items()}, 100)
    return f"{nombre}: " + ", ".join(f"{k} {n} %" for k, n in sorted(reparto.items(), key=lambda x: -x[1]) if n)


def enlaces(proyectos):
    """HTML de la ciudad. Va en una sola línea: cualquier espacio abriría huecos entre edificios."""
    ancho = math.floor(1000 / len(proyectos)) / 10
    html = (f'<a href="https://github.com/{USUARIO}?tab=repositories">'
            f'<img src="assets/cielo.svg" width="{ancho * len(proyectos):.1f}%" align="top" alt="Nixon Cruz"></a><br>')
    for i, (nombre, lenguajes) in enumerate(proyectos):
        detalle = escape(resumen(nombre, lenguajes))
        html += (f'<a href="https://github.com/{USUARIO}/{nombre}" title="{detalle}">'
                 f'<img src="assets/edificio-{i + 1}.svg" width="{ancho}%" align="top" alt="{detalle}" title="{detalle}"></a>')
    return html


def estadisticas(usuario, proyectos):
    media = media_por_proyecto(proyectos)
    colores = {k: v[1] for _, l in proyectos for k, v in l.items()}
    filas = [(k, v) for k, v in media if v >= .01][:10]
    tope = max(round(v * 100) for _, v in filas)
    alto = max(40 + len(filas) * 28, 270)
    paso = 340 / tope
    c = [rect(0, 0, 840, alto, T["panel"], ' rx="10"')]
    for i, (nombre, parte) in enumerate(filas):
        y, pct = 26 + i * 28, round(parte * 100)
        c.append(texto(32, y + 13, nombre, T["texto"], 15))
        for n in range(tope):
            c.append(rect(144 + n * paso, y, paso * .76, 15, colores[nombre] if n < pct else T["vacia"]))
        c.append(texto(494, y + 13, f"{pct} %", T["texto"], 15))
    total = usuario["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    for i, (n, etiqueta) in enumerate([(total, "contribuciones en un año"), (len(proyectos), "proyectos con código"),
                                       (len(media), "lenguajes")]):
        c.append(texto(612, 60 + i * 84, str(n), T["texto"], 42))
        c.append(texto(612, 82 + i * 84, etiqueta, T["tenue"], 14))
    titulo = ", ".join(f"{k} {round(v * 100)} %" for k, v in filas)
    return svg(840, alto, f"{total} contribuciones en un año, {len(proyectos)} proyectos. {titulo}", c)


def rellenar(readme, marca, contenido):
    nuevo, cambios = re.subn(f"(<!-- {marca} -->).*?(<!-- /{marca} -->)",
                             lambda m: m[1] + contenido + m[2], readme, flags=re.S)
    if cambios != 1:
        raise SystemExit(f"No encuentro las marcas <!-- {marca} --> en README.md")
    return nuevo


if __name__ == "__main__":
    assert repartir({"a": 1, "b": 1, "c": 1}, 10) == {"a": 4, "b": 3, "c": 3}
    assert sum(repartir({"a": 9999, "b": 1}, 12).values()) == 12
    usuario = pedir_datos()
    proyectos = proyectos_con_codigo(usuario)
    if not proyectos:
        raise SystemExit("GitHub no devolvió proyectos; dejo las imágenes como estaban")
    visibles = proyectos[-MAX_EDIFICIOS:]
    piezas = {**ciudad(visibles), "datos.svg": estadisticas(usuario, proyectos)}
    lenguajes = [k for k, v in media_por_proyecto(proyectos) if v >= .01 and k not in EN_WEB]
    readme = README.read_text(encoding="utf-8")
    readme = rellenar(readme, "ciudad", "\n" + enlaces(visibles) + "\n")
    readme = rellenar(readme, "lenguajes", ", ".join(dict.fromkeys(lenguajes + LENGUAJES_FIJOS)))
    for viejo in ASSETS.glob("*.svg"):
        viejo.unlink()
    for archivo, contenido in piezas.items():
        (ASSETS / archivo).write_text(contenido, encoding="utf-8", newline="\n")
    README.write_text(readme, encoding="utf-8", newline="\n")
