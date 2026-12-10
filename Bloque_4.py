# Proyecto Mundial 2026 - Bloque 4
# Adquisición y Visualización de Datos - Grupo 19
# Consultas a las APIs de football-data.org y OpenStreetMap, análisis de las fechas de
# nacimiento y de las 5 grandes ligas, y mapa de los estadios con Plotly y Streamlit
#
# Para ejecutarlo (desde la carpeta donde está este archivo):
#   python -m streamlit run Bloque_4.py
#
# En la misma carpeta tienen que estar los Excel de partidos y de jugadores del Bloque 1
# (partidosWC26.xlsx y jugadoresWC26.xlsx o jugadoresWC2026.xlsx).
#
# La primera vez el script descarga los datos de las APIs y pide el token de football-data.org
# EN LA TERMINAL desde la que se ha lanzado (no en el navegador). Tarda algo más de un minuto
# porque respeta los límites de llamadas de las dos APIs. Las respuestas se guardan en las
# carpetas cache_fd y cache_osm, así que las siguientes veces ya no pide el token ni hace
# ninguna llamada.


# =============================================================================
# EJERCICIOS 2 y 5. Documentación de las APIs
# =============================================================================
# API de fútbol: football-data.org (opción 2 del enunciado), versión v4.
#   - Documentación: https://www.football-data.org/documentation/quickstart
#   - Se identifica cada llamada con la cabecera "X-Auth-Token" y el token que llega por correo.
#   - El plan gratuito incluye 12 competiciones (entre ellas el Mundial "WC" y las cinco grandes
#     ligas: "PD" España, "PL" Inglaterra, "BL1" Alemania, "SA" Italia y "FL1" Francia) y permite
#     10 llamadas por minuto.
#   - Consulta que usamos: /v4/competitions/{codigo}/teams?season={año}. Devuelve todos los equipos
#     de la competición y dentro de cada equipo su plantilla ("squad"), con el id del jugador, el
#     nombre, la posición, la fecha de nacimiento y la nacionalidad.
#   - Elegimos esta API en vez de api-football.com porque el plan gratuito de api-football no deja
#     consultar la temporada 2026 (responde "Free plans do not have access to this season") y
#     además devuelve los jugadores de 20 en 20, con un límite de 100 llamadas al día.
#   - Con football-data.org cada llamada trae una competición entera, así que bastan 6 llamadas:
#     1 para el Mundial 2026 y 5 para las ligas. De las ligas pedimos la temporada 2025 (la
#     2025-26), que es la última antes del Mundial y por tanto el club con el que cada jugador
#     llegó al torneo.
#   - El id del jugador es el mismo en el Mundial y en las ligas, así que podemos saber qué
#     jugadores del Mundial juegan en una gran liga cruzando por id, sin depender de cómo esté
#     escrito el nombre.
#
# API de mapas: OpenStreetMap.
#   - La API v0.6 que indica el enunciado (https://wiki.openstreetmap.org/wiki/API_v0.6) sirve para
#     editar el mapa y para pedir elementos por su id o por una zona, pero no busca sitios por su
#     nombre. Para eso OpenStreetMap tiene su buscador oficial, Nominatim
#     (https://nominatim.org/release-docs/latest/api/Search/), que trabaja sobre los mismos datos.
#   - Consulta que usamos: https://nominatim.openstreetmap.org/search?q={nombre}&format=jsonv2
#     Devuelve la latitud ("lat") y la longitud ("lon") del sitio. No necesita usuario ni clave.
#   - Su política de uso pide como máximo 1 llamada por segundo y una cabecera "User-Agent" que
#     identifique la aplicación. Son 16 estadios, así que hacemos 16 llamadas.

import os
import re
import json
import time
import difflib
import unicodedata

import requests
import pandas as pd
import streamlit as st
import plotly.express as px
from scipy.stats import chisquare, chi2_contingency

st.set_page_config(page_title="Mundial 2026 - Bloque 4", layout="wide")
st.title("Mundial 2026 - Bloque 4")

# Trabajamos siempre en la carpeta del script para que encuentre los Excel y las cachés
# aunque se lance desde otra carpeta
os.chdir(os.path.dirname(os.path.abspath(__file__)))

URL_FUTBOL = "https://api.football-data.org/v4/"
URL_MAPAS = "https://nominatim.openstreetmap.org/search"
CACHE_FUTBOL = "cache_fd"
CACHE_MAPAS = "cache_osm"

# Las cinco grandes ligas con su código en la API. El color de cada liga es siempre el mismo
# en todos los gráficos
LIGAS = {"PL": "Premier League (Inglaterra)", "BL1": "Bundesliga (Alemania)", "PD": "LaLiga (España)",
         "FL1": "Ligue 1 (Francia)", "SA": "Serie A (Italia)"}
OTRAS = "Otras ligas"
COLORES_LIGAS = {LIGAS["PL"]: "#257de0", LIGAS["BL1"]: "#f47230", LIGAS["PD"]: "#00b894",
                 LIGAS["FL1"]: "#f2a600", LIGAS["SA"]: "#ee7fac", OTRAS: "#c2c2c2"}

# Rondas en orden de competición y con el nombre en español para los selectores
RONDAS = {"Group Stage": "Fase de grupos", "Round of 32": "Dieciseisavos de final",
          "Round of 16": "Octavos de final", "Quarter-finals": "Cuartos de final",
          "Semi-finals": "Semifinales", "Third-place match": "Tercer puesto", "Final": "Final"}

# Selecciones que la API escribe distinto que nuestro Excel
SELECCIONES_API = {"Bosnia-Herzegovina": "Bosnia and Herzegovina", "Cape Verde Islands": "Cabo Verde",
                   "Iran": "IR Iran", "Ivory Coast": "Côte d'Ivoire", "Turkey": "Türkiye",
                   "United States": "USA"}

POSICIONES_API = {"Goalkeeper": "Portero", "Defence": "Defensa", "Midfield": "Centrocampista",
                  "Offence": "Delantero"}


# Dos funciones pequeñas para escribir los números como en español

def num(valor, decimales=1):
    # escribe un número con coma decimal, como se hace en español
    return f"{valor:.{decimales}f}".replace(".", ",")


def miles(valor):
    # escribe un número entero con punto en los miles
    return f"{valor:,}".replace(",", ".")


# =============================================================================
# 1. Consultas a las APIs
# =============================================================================

# El token no se escribe en el código porque es personal: lo teclea quien ejecuta el script.
# Se guarda en esta variable para pedirlo una sola vez aunque se hagan varias llamadas.
token = None


def pedir_token():
    global token
    if token is None:
        # input() pregunta en la terminal, por eso avisamos también en la página
        aviso = st.empty()
        aviso.info("Escribe tu token de football-data.org en la terminal desde la que has lanzado "
                   "el script y pulsa Enter. La descarga tarda algo más de un minuto.")
        token = input("Escribe tu token: ").strip()
        aviso.empty()
    return token


def plantillas(competicion, temporada):
    # Devuelve los equipos de una competición con sus plantillas.
    # Si la respuesta ya está guardada la leemos del disco y no gastamos ninguna llamada.
    ruta = os.path.join(CACHE_FUTBOL, f"teams_{competicion}_{temporada}.json")
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)

    token = pedir_token()
    respuesta = requests.get(URL_FUTBOL + f"competitions/{competicion}/teams",
                             params={"season": temporada},
                             headers={"X-Auth-Token": token}, timeout=60)
    # si la API da un error paramos, para no seguir mandando llamadas que también van a fallar
    if respuesta.status_code != 200:
        st.error(f"Error {respuesta.status_code} de football-data.org: {respuesta.text[:300]}")
        st.stop()
    datos = respuesta.json()
    os.makedirs(CACHE_FUTBOL, exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False)
    time.sleep(7)   # 10 llamadas por minuto como máximo
    return datos


def coordenadas(nombre):
    # Busca un sitio por su nombre en Nominatim y devuelve latitud, longitud y código del país.
    # Igual que antes, cada respuesta se guarda en disco para no repetir la llamada.
    ruta = os.path.join(CACHE_MAPAS, re.sub(r"[^A-Za-z0-9]", "_", nombre) + ".json")
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            resultados = json.load(f)
    else:
        # limit=1 para quedarnos con el mejor resultado y addressdetails=1 para que diga el país
        # y poder comprobarlo
        parametros = {"q": nombre, "format": "jsonv2", "limit": 1, "addressdetails": 1}
        cabeceras = {"User-Agent": "ProyectoMundial2026-ICAI-grupo19"}
        respuesta = requests.get(URL_MAPAS, params=parametros, headers=cabeceras, timeout=60)
        if respuesta.status_code != 200:
            # a veces el servidor rechaza alguna llamada por ir demasiado seguidas: esperamos
            # y lo intentamos una sola vez más
            time.sleep(10)
            respuesta = requests.get(URL_MAPAS, params=parametros, headers=cabeceras, timeout=60)
        if respuesta.status_code != 200:
            st.error(f"Error {respuesta.status_code} de OpenStreetMap al buscar {nombre}")
            st.stop()
        resultados = respuesta.json()
        os.makedirs(CACHE_MAPAS, exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(resultados, f, ensure_ascii=False)
        time.sleep(2)   # 1 llamada por segundo como máximo
    if len(resultados) == 0:
        return None, None, None
    sitio = resultados[0]
    return float(sitio["lat"]), float(sitio["lon"]), sitio["address"]["country_code"].upper()


# =============================================================================
# 2. Carga y preparación de los datos
# =============================================================================

def palabras(nombre):
    # Deja un nombre en minúsculas, sin tildes ni símbolos, y lo separa en palabras.
    # En el Excel hay nombres con el apellido pegado delante en mayúsculas, como
    # "RAMOSGonçalo Goncalo". La primera expresión regular mete un espacio detrás de ese
    # apellido para que cuente como una palabra más ("RAMOS Gonçalo Goncalo").
    nombre = re.sub(r"^([A-ZÀ-Ý]{3,})(?=[A-ZÀ-Ý][a-zà-ÿ])", r"\1 ", str(nombre))
    # NFKD separa cada letra de su tilde y al pasar a ascii las tildes se pierden
    nombre = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", nombre).split()


def emparejar(jugadores, mundial):
    # Busca para cada jugador del Excel su id en la API. Se compara solo con los jugadores de su
    # misma selección (26 nombres), que es lo que evita casi todas las confusiones. Tres pasos:
    #   1. el nombre es igual quitando tildes, mayúsculas y espacios
    #   2. todas las palabras del nombre corto están en el largo ("Harry Edward Kane" y "Harry Kane")
    #   3. el nombre se parece mucho ("Antonio Ruediger" y "Antonio Rüdiger")
    # Solo se acepta una pareja si es única en los dos sentidos: el jugador del Excel tiene un solo
    # candidato y ese candidato no lo es de ningún otro jugador. Así, si en Brasil hay dos
    # "Ederson" en el Excel y uno en la API, no se empareja ninguno en vez de arriesgarse a
    # cruzarlos. El que no encaja en ningún paso se queda sin emparejar, porque es mejor no tener
    # el dato que tenerlo mal.
    ids = pd.Series(pd.NA, index=jugadores.index, dtype="Int64")
    for seleccion, grupo in jugadores.groupby("seleccion_nacional"):
        de_la_api = mundial[mundial["seleccion"] == seleccion]
        libres = {fila["id_api"]: palabras(fila["nombre_api"]) for _, fila in de_la_api.iterrows()}
        pendientes = {i: palabras(nombre) for i, nombre in grupo["nombre_jugador"].items()}
        for paso in (1, 2, 3):
            # candidatos de cada jugador del Excel en este paso
            candidatos = {}
            for i, a in pendientes.items():
                if len(a) == 0:
                    candidatos[i] = []
                elif paso == 1:
                    candidatos[i] = [k for k, b in libres.items() if "".join(a) == "".join(b)]
                elif paso == 2:
                    candidatos[i] = [k for k, b in libres.items() if set(a) <= set(b) or set(b) <= set(a)]
                elif len(a) == 1:
                    # un nombre de una sola palabra ("Henrique") es muy poca información para
                    # darlo por bueno solo porque se parezca a otro
                    candidatos[i] = []
                else:
                    # get_close_matches da los textos más parecidos. Con cutoff=0.8 pedimos un
                    # parecido del 80 %. Probamos también con 0.6, pero entraban parejas falsas (por
                    # ejemplo "Alhussein Alhashmi" con "Tahsin Jamshid"), y con 0.7, que dejaba alguna
                    # dudosa. Con 0.8 salen 72 parejas en este paso, las revisamos una a una y todas
                    # son el mismo jugador escrito de otra forma.
                    parecidos = difflib.get_close_matches("".join(a), ["".join(b) for b in libres.values()],
                                                          n=1, cutoff=0.8)
                    candidatos[i] = [k for k, b in libres.items() if parecidos and "".join(b) == parecidos[0]]
            # veces que cada jugador de la API sale como candidato
            todos = [k for lista in candidatos.values() for k in lista]
            for i, lista in candidatos.items():
                if len(lista) == 1 and todos.count(lista[0]) == 1:
                    ids[i] = lista[0]
                    del libres[lista[0]]
                    del pendientes[i]
    return ids


# st.cache_data guarda el resultado de la función para que Streamlit no vuelva a leer los
# archivos ni a emparejar los nombres cada vez que se mueve un selector
@st.cache_data
def cargar_datos():
    partidos = pd.read_excel("partidosWC26.xlsx")
    # El enunciado llama al Excel de jugadores jugadoresWC2026.xlsx y el de resultados del Bloque 1
    # que nos pasaron se llama jugadoresWC26.xlsx, así que aceptamos cualquiera de los dos nombres
    if os.path.exists("jugadoresWC26.xlsx"):
        jugadores = pd.read_excel("jugadoresWC26.xlsx")
    else:
        jugadores = pd.read_excel("jugadoresWC2026.xlsx")

    # En partidos hay rondas con espacios de sobra y un país escrito "usa" en minúsculas
    partidos["ronda"] = partidos["ronda"].str.strip()
    partidos["pais_partido"] = partidos["pais_partido"].str.strip().str.upper()
    partidos["ronda_es"] = partidos["ronda"].map(RONDAS)

    # Jugadores del Mundial 2026 según la API: una fila por jugador
    filas = []
    for equipo in plantillas("WC", 2026)["teams"]:
        for jugador in equipo["squad"]:
            filas.append({"id_api": jugador["id"], "nombre_api": jugador["name"],
                          "seleccion": SELECCIONES_API.get(equipo["name"], equipo["name"]),
                          "posicion_api": jugador["position"],
                          "fecha_nacimiento": jugador["dateOfBirth"]})
    mundial = pd.DataFrame(filas)
    # En la plantilla de Senegal la API mete al seleccionador con posición "Coach". Lo quitamos
    # y así quedan 1.248 jugadores, 26 por selección, los mismos números que en nuestro Excel.
    mundial = mundial[mundial["posicion_api"] != "Coach"].reset_index(drop=True)
    mundial["posicion_api"] = mundial["posicion_api"].map(POSICIONES_API)
    mundial["fecha_nacimiento"] = pd.to_datetime(mundial["fecha_nacimiento"])

    # Jugadores de las cinco grandes ligas en la temporada 2025-26
    filas = []
    for codigo, nombre_liga in LIGAS.items():
        for equipo in plantillas(codigo, 2025)["teams"]:
            for jugador in equipo["squad"]:
                filas.append({"id_api": jugador["id"], "liga": nombre_liga, "club_api": equipo["name"]})
    ligas = pd.DataFrame(filas)

    # A cada jugador del Mundial le ponemos su liga cruzando por el id de la API.
    # El que no está en ninguna de las cinco juega en otra liga.
    mundial = mundial.merge(ligas, on="id_api", how="left")
    mundial["liga"] = mundial["liga"].fillna(OTRAS)
    mundial["club_api"] = mundial["club_api"].fillna("No disponible")

    # Ronda más lejana a la que llegó cada selección (su éxito en el torneo). Los cuatro
    # semifinalistas van juntos porque después juegan o la final o el tercer puesto.
    orden = {ronda: i for i, ronda in enumerate(RONDAS)}
    locales = partidos[["seleccion_local", "ronda"]].rename(columns={"seleccion_local": "seleccion"})
    visitantes = partidos[["seleccion_visitante", "ronda"]].rename(columns={"seleccion_visitante": "seleccion"})
    jugados = pd.concat([locales, visitantes])
    jugados["num"] = jugados["ronda"].map(orden).clip(upper=orden["Semi-finals"])
    ronda_max = jugados.groupby("seleccion")["num"].max()
    nombres_rondas = list(RONDAS.values())
    mundial["ronda_alcanzada"] = mundial["seleccion"].map(ronda_max).map(lambda n: nombres_rondas[n])

    # Añadimos al DataFrame original de jugadores los datos de la API
    jugadores["id_api"] = emparejar(jugadores, mundial)
    jugadores = jugadores.merge(mundial[["id_api", "fecha_nacimiento", "liga", "club_api"]],
                                on="id_api", how="left")

    # Coordenadas de los estadios. Partimos de los nombres de estadio del Excel de partidos.
    estadios = partidos[["estadio", "ciudad_partido", "pais_partido"]].drop_duplicates("estadio")
    estadios = estadios.sort_values("estadio").reset_index(drop=True)
    # El Excel trae el nombre de la FIFA y entre paréntesis el nombre real del estadio, por ejemplo
    # "New York New Jersey Stadium (MetLife Stadium)". En OpenStreetMap los estadios están con su
    # nombre real, así que buscamos lo que va dentro del paréntesis.
    estadios["nombre_busqueda"] = estadios["estadio"].str.extract(r"\((.+)\)$")[0]
    busquedas = [coordenadas(nombre) for nombre in estadios["nombre_busqueda"]]
    estadios[["latitud", "longitud", "pais_osm"]] = pd.DataFrame(busquedas, index=estadios.index)
    # Comprobamos que el sitio encontrado está en el mismo país que dice el Excel
    paises = {"USA": "US", "MEX": "MX", "CAN": "CA"}
    estadios["pais_correcto"] = estadios["pais_partido"].map(paises) == estadios["pais_osm"]
    # Guardamos las coordenadas en un Excel, que es el resultado del ejercicio 6
    estadios[["estadio", "ciudad_partido", "pais_partido", "latitud", "longitud"]].to_excel(
        "estadiosWC26.xlsx", index=False)

    return partidos, jugadores, mundial, ligas, estadios


partidos, jugadores, mundial, ligas, estadios = cargar_datos()

st.caption("Datos: football-data.org (plantillas del Mundial 2026 y de las cinco grandes ligas en la "
           "temporada 2025-26), OpenStreetMap (coordenadas de los estadios) y los Excel del Bloque 1.")

pestana_nacimiento, pestana_ligas, pestana_mapa = st.tabs(
    ["Ejercicio 3. Fecha de nacimiento", "Ejercicio 4. Grandes ligas", "Ejercicios 6 y 7. Estadios"])


# =============================================================================
# EJERCICIO 3. Fecha de nacimiento de los jugadores del Mundial
# =============================================================================
with pestana_nacimiento:
    st.header("¿Nacen más futbolistas del Mundial a principios de año?")

    # Para este ejercicio usamos las fechas tal cual vienen de la API, sin pasar por los nombres
    # del Excel: tenemos la fecha de 1.247 de los 1.248 jugadores (solo falta Findlay Curtis, de
    # Escocia, que la API trae vacía). Con el 99,9 % de los jugadores la muestra es prácticamente
    # la población entera, así que es representativa.
    con_fecha = mundial.dropna(subset=["fecha_nacimiento"]).copy()
    con_fecha["mes"] = con_fecha["fecha_nacimiento"].dt.month
    con_fecha["trimestre"] = con_fecha["fecha_nacimiento"].dt.quarter

    MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    TRIMESTRES = ["1.º (ene-mar)", "2.º (abr-jun)", "3.º (jul-sep)", "4.º (oct-dic)"]
    # Días de cada mes (febrero con 28,25 por los bisiestos). Si la fecha de nacimiento no
    # influyera, en cada mes nacería una parte de jugadores proporcional a sus días.
    DIAS_MES = pd.Series([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], index=range(1, 13))
    DIAS_TRIMESTRE = pd.Series([90.25, 91, 92, 92], index=range(1, 5))

    st.subheader("Distribución de los nacimientos a lo largo del año")
    col1, col2 = st.columns(2)
    agrupar = col1.selectbox("Agrupar por", ["Mes", "Trimestre"])
    posicion = col2.selectbox("Posición", ["Todas"] + list(POSICIONES_API.values()))

    filtrados = con_fecha
    if posicion != "Todas":
        filtrados = filtrados[filtrados["posicion_api"] == posicion]

    # El tope del eje vertical es fijo para cada forma de agrupar. Está puesto por encima del
    # valor más alto que sale con cualquier posición (13,1 % por meses con los porteros y 33,1 %
    # por trimestres), así no cambia con el filtro y ninguna barra se corta.
    if agrupar == "Mes":
        columna, etiquetas, dias, tope = "mes", MESES, DIAS_MES, 16
    else:
        columna, etiquetas, dias, tope = "trimestre", TRIMESTRES, DIAS_TRIMESTRE, 40

    # Jugadores nacidos en cada periodo. reindex pone un 0 en los periodos sin ningún jugador.
    observados = filtrados[columna].value_counts().reindex(dias.index, fill_value=0)
    esperados = dias / dias.sum() * len(filtrados)
    tabla = pd.DataFrame({"periodo": etiquetas, "jugadores": observados.values,
                          "porcentaje": observados.values / len(filtrados) * 100,
                          "esperado": dias.values / dias.sum() * 100})

    # Prueba chi-cuadrado: compara los jugadores que hay en cada periodo con los que habría si
    # todos los días del año fueran igual de probables. Si el p-valor es menor que 0,05 la
    # diferencia es demasiado grande para ser casualidad.
    estadistico, p_valor = chisquare(observados.values, esperados.values)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Jugadores con fecha", len(filtrados))
    m2.metric("Nacidos de enero a junio", num((filtrados["mes"] <= 6).mean() * 100) + " %")
    m3.metric("Nacidos en el 1.er trimestre", num((filtrados["trimestre"] == 1).mean() * 100) + " %")
    m4.metric(f"p-valor (chi-cuadrado = {num(estadistico)})", num(p_valor, 4))

    # La prueba chi-cuadrado solo es fiable si se esperan al menos 5 jugadores en cada periodo
    if esperados.min() < 5:
        st.warning("Con estos filtros quedan muy pocos jugadores por periodo (menos de 5 esperados) "
                   "y el p-valor no es fiable.")

    # Gráfico de barras: es una variable con pocas categorías ordenadas (meses o trimestres) y lo
    # que se compara es la altura de cada una con lo esperado. Usamos porcentajes y no número de
    # jugadores para que el eje vertical sea siempre el mismo aunque se cambien los filtros.
    # Los rombos marcan lo que le tocaría a cada periodo por sus días.
    fig_nac = px.bar(tabla, x="periodo", y="porcentaje",
                     hover_data={"periodo": False, "jugadores": True, "porcentaje": ":.1f", "esperado": ":.1f"},
                     labels={"periodo": agrupar + " de nacimiento", "porcentaje": "% de los jugadores",
                             "jugadores": "Jugadores", "esperado": "% esperado"},
                     title=f"Jugadores del Mundial 2026 según su {agrupar.lower()} de nacimiento")
    fig_nac.update_traces(marker_color="#257de0", name="Jugadores del Mundial", showlegend=True)
    fig_nac.add_scatter(x=tabla["periodo"], y=tabla["esperado"], mode="markers",
                        name="Esperado por días del periodo", hoverinfo="skip",
                        marker={"symbol": "diamond", "size": 11, "color": "#f47230"})
    fig_nac.update_yaxes(range=[0, tope])
    # separators=",." hace que Plotly escriba los decimales con coma
    fig_nac.update_layout(legend={"orientation": "h", "y": 1.08, "x": 0}, separators=",.")
    st.plotly_chart(fig_nac)

    st.subheader("Relación con el éxito deportivo (todos los jugadores)")

    # Relación con el éxito deportivo: para cada ronda alcanzada, qué parte de los jugadores de
    # esas selecciones nació en la primera mitad del año. Si el efecto creciera con el éxito,
    # las barras subirían hacia la derecha.
    por_ronda = con_fecha.groupby("ronda_alcanzada").agg(
        jugadores=("mes", "size"),
        primer_semestre=("mes", lambda m: (m <= 6).mean() * 100)).reindex(list(RONDAS.values())[:5]).reset_index()
    por_ronda["texto"] = por_ronda["primer_semestre"].map(lambda v: num(v) + " %")
    fig_ronda = px.bar(por_ronda, x="ronda_alcanzada", y="primer_semestre", text="texto",
                       hover_data={"ronda_alcanzada": False, "jugadores": True, "primer_semestre": False,
                                   "texto": False},
                       labels={"ronda_alcanzada": "Ronda alcanzada por la selección",
                               "primer_semestre": "% nacidos de enero a junio", "jugadores": "Jugadores"},
                       title="Nacidos en la primera mitad del año según lo lejos que llegó su selección")
    # el porcentaje va escrito encima de cada barra para que no lo tape la línea de lo esperado
    fig_ronda.update_traces(marker_color="#257de0", name="Jugadores del Mundial", showlegend=True,
                            textposition="outside")
    # la línea marca el 49,6 % que saldría por los días que tiene la primera mitad del año
    esperado_semestre = DIAS_MES[:6].sum() / DIAS_MES.sum() * 100
    fig_ronda.add_scatter(x=por_ronda["ronda_alcanzada"], y=[esperado_semestre] * len(por_ronda), mode="lines",
                          line={"dash": "dash", "color": "#f47230", "width": 2}, hoverinfo="skip",
                          name="Esperado por días (" + num(esperado_semestre) + " %)")
    fig_ronda.update_yaxes(range=[0, 70])
    fig_ronda.update_layout(legend={"orientation": "h", "y": 1.08, "x": 0})
    st.plotly_chart(fig_ronda)

    # Para no decirlo a ojo, comprobamos con otra prueba chi-cuadrado si la ronda alcanzada y haber
    # nacido en la primera o en la segunda mitad del año tienen relación. chi2_contingency es la
    # versión para tablas de dos variables (aquí 5 rondas por 2 mitades del año).
    tabla_rondas = pd.crosstab(con_fecha["ronda_alcanzada"], con_fecha["mes"] <= 6)
    p_rondas = chi2_contingency(tabla_rondas)[1]
    st.markdown(f"**Prueba chi-cuadrado entre ronda alcanzada y mitad del año de nacimiento:** p-valor = "
                f"{num(p_rondas, 2)}. Al ser mayor que 0,05 no se puede decir que haya relación.")

    # Lo mismo jugador a jugador: los que jugaron algún partido frente a los que no jugaron.
    # Aquí sí hacen falta los minutos del Excel, así que solo entran los jugadores que hemos
    # podido emparejar por nombre con la API.
    emparejados = jugadores.dropna(subset=["fecha_nacimiento"])
    jugaron = emparejados[emparejados["partidos_jugados"] > 0]
    no_jugaron = emparejados[emparejados["partidos_jugados"] == 0]
    st.markdown(
        f"**Jugador a jugador.** Tenemos emparejados por nombre y con fecha {miles(len(emparejados))} de los "
        f"{miles(len(jugadores))} "
        f"jugadores del Excel ({len(emparejados) / len(jugadores) * 100:.0f} %). De los {len(jugaron)} que jugaron "
        f"al menos un partido, el {num((jugaron['fecha_nacimiento'].dt.month <= 6).mean() * 100)} % nació de enero a "
        f"junio; de los {len(no_jugaron)} que no jugaron, el "
        f"{num((no_jugaron['fecha_nacimiento'].dt.month <= 6).mean() * 100)} %.")

    st.markdown("""
**Conclusiones**
- Sí hay más jugadores nacidos a principios de año. De los 1.247 jugadores con fecha, el 55,2 % nació de enero
  a junio (lo esperado por días es el 49,6 %) y el 28,8 % en el primer trimestre frente al 20,4 % en el cuarto.
- La diferencia no es casualidad: la prueba chi-cuadrado da un p-valor de 0,0035 por meses y menor de 0,001 por
  trimestres. Los tres meses con menos jugadores son octubre, noviembre y diciembre.
- Por posición, donde más se ve es en los porteros (60,7 % nacidos de enero a junio). Al separar por posiciones
  quedan menos jugadores: por meses ninguna es significativa por sí sola y por trimestres lo son los porteros
  (p = 0,005) y los defensas (p = 0,009).
- En cambio, dentro del Mundial no se ve que llegar más lejos vaya unido a nacer antes: el porcentaje va del
  50 % al 59 % según la ronda, sin un orden claro, y la prueba chi-cuadrado entre las dos variables da un
  p-valor de 0,31. Los grupos de las últimas rondas son además pequeños (104 jugadores).
- Hay que tener en cuenta que lo "esperado" supone que nacen los mismos niños todos los días del año y que en
  todos los países las categorías inferiores se cortan el 1 de enero, y eso no es exactamente así.
- La explicación habitual es el "efecto de la edad relativa": en las categorías inferiores los nacidos en enero
  compiten con chicos casi un año menores y es más fácil que los seleccionen. Nuestros datos encajan con que ese
  efecto ayuda a llegar a la élite, pero no demuestran que una vez allí siga dando ventaja.
""")
    # Conclusiones (se repiten aquí para quien lea solo el código):
    # - 55,2 % nacidos de enero a junio frente al 49,6 % esperado; 28,8 % en el 1.er trimestre y
    #   20,4 % en el 4.º. Chi-cuadrado: p = 0,0035 por meses y p < 0,001 por trimestres.
    # - Dentro del Mundial el porcentaje no crece con la ronda alcanzada (p = 0,31), así que la fecha de
    #   nacimiento parece influir en llegar a ser profesional de élite y no en el éxito dentro del torneo.


# =============================================================================
# EJERCICIO 4. Jugadores de las cinco grandes ligas en el Mundial
# =============================================================================
with pestana_ligas:
    st.header("Las cinco grandes ligas en el Mundial 2026")

    # "Han disputado el Mundial" se puede entender de dos formas y damos las dos:
    #   - estar convocado (en la lista de 26 de una selección): sale directamente de la API
    #   - haber jugado al menos un partido: los partidos jugados están en el Excel del Bloque 1,
    #     así que solo se puede saber para los jugadores emparejados por nombre
    total_ligas = len(ligas)
    en_grandes = mundial[mundial["liga"] != OTRAS]
    emparejados = jugadores.dropna(subset=["id_api"])
    emp_grandes = emparejados[emparejados["liga"] != OTRAS]
    jugaron_grandes = (emp_grandes["partidos_jugados"] > 0).sum()

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Jugadores en las 5 grandes ligas (2025-26)", miles(total_ligas))
    m2.metric("De ellos, convocados al Mundial 2026", len(en_grandes))
    m3.metric("% de los jugadores del Mundial", num(len(en_grandes) / len(mundial) * 100) + " %")
    m4.metric("Convocados que jugaron algún partido", num(jugaron_grandes / len(emp_grandes) * 100, 0) + " %")
    st.caption(f"El último dato sale de los {len(emp_grandes)} convocados de grandes ligas que hemos podido "
               f"emparejar por nombre con el Excel del Bloque 1: {jugaron_grandes} jugaron al menos un partido.")

    # 4.1 Ligas más representadas. Barras horizontales ordenadas de mayor a menor, que es la forma
    # más directa de comparar cinco cantidades. Cada liga lleva su color fijo.
    por_liga = en_grandes["liga"].value_counts().reset_index()
    por_liga.columns = ["liga", "jugadores"]
    por_liga["plantillas"] = por_liga["liga"].map(ligas["liga"].value_counts())
    por_liga["texto"] = por_liga["jugadores"].astype(str)
    fig_ligas = px.bar(por_liga, x="jugadores", y="liga", orientation="h", color="liga", text="texto",
                       color_discrete_map=COLORES_LIGAS,
                       hover_data={"liga": False, "texto": False, "jugadores": True, "plantillas": True},
                       labels={"jugadores": "Jugadores en el Mundial 2026", "liga": "",
                               "plantillas": "Jugadores en la liga"},
                       title="Jugadores del Mundial 2026 que juegan en cada gran liga")
    fig_ligas.update_layout(showlegend=False, yaxis={"categoryorder": "total ascending"})
    fig_ligas.update_xaxes(range=[0, 180])
    st.plotly_chart(fig_ligas)

    # 4.2 Distribución por selección. Barras apiladas: cada barra es una selección y se reparte
    # entre las cinco ligas y el resto. Como todas las selecciones tienen 26 jugadores, las barras
    # miden lo mismo y se pueden comparar directamente. Van ordenadas por el número de jugadores
    # en grandes ligas para que se vea el escalón entre unas selecciones y otras.
    reparto = mundial.groupby(["seleccion", "liga"]).size().reset_index(name="jugadores")
    selecciones = sorted(mundial["seleccion"].unique())
    en_grandes_sel = en_grandes.groupby("seleccion").size().reindex(selecciones, fill_value=0)
    orden_sel = en_grandes_sel.sort_values(kind="stable").index.tolist()
    fig_sel = px.bar(reparto, x="jugadores", y="seleccion", color="liga", orientation="h",
                     color_discrete_map=COLORES_LIGAS,
                     category_orders={"seleccion": orden_sel[::-1], "liga": list(LIGAS.values()) + [OTRAS]},
                     hover_name="seleccion", hover_data={"seleccion": False, "liga": True, "jugadores": True},
                     labels={"jugadores": "Jugadores (de 26)", "seleccion": "", "liga": "Liga"},
                     title="Reparto de los 26 jugadores de cada selección por liga", height=1100)
    fig_sel.update_xaxes(range=[0, 26], dtick=2)
    fig_sel.update_layout(legend={"orientation": "h", "y": 1.03, "x": 0, "title": None})
    st.plotly_chart(fig_sel)

    # Detalle de una selección, con un selector por nombre
    elegida = st.selectbox("Ver los jugadores de una selección", selecciones,
                           index=selecciones.index("Spain"))
    detalle = mundial[mundial["seleccion"] == elegida][["nombre_api", "posicion_api", "liga", "club_api"]]
    detalle.columns = ["Jugador", "Posición", "Liga", "Club (API)"]
    st.dataframe(detalle.sort_values(["Liga", "Jugador"]), hide_index=True)

    # 4.3 Comparación con los Mundiales de 2018 y 2022 (datos del enunciado). Como el número
    # total de jugadores cambia de un Mundial a otro, lo que se compara es el porcentaje. Va en
    # un gráfico aparte del número de jugadores para no mezclar dos escalas en el mismo eje.
    historico = pd.DataFrame({"mundial": ["2018 (32 selecciones)", "2022 (32 selecciones)", "2026 (48 selecciones)"],
                              "total": [736, 831, len(mundial)],
                              "grandes": [385, 417, len(en_grandes)]})
    historico["otras"] = historico["total"] - historico["grandes"]
    historico["porcentaje"] = historico["grandes"] / historico["total"] * 100
    historico["texto"] = historico["porcentaje"].map(lambda v: num(v) + " %")

    c1, c2 = st.columns(2)
    fig_pct = px.bar(historico, x="mundial", y="porcentaje", text="texto",
                     hover_data={"mundial": False, "texto": False, "porcentaje": False, "grandes": True, "total": True},
                     labels={"mundial": "", "porcentaje": "% de jugadores en las 5 grandes ligas",
                             "grandes": "En grandes ligas", "total": "Jugadores totales"},
                     title="% de los jugadores de cada Mundial que juega en las 5 grandes ligas")
    fig_pct.update_traces(marker_color="#257de0")
    fig_pct.update_yaxes(range=[0, 100])
    c1.plotly_chart(fig_pct)

    largo = historico.melt(id_vars="mundial", value_vars=["grandes", "otras"], var_name="grupo", value_name="jugadores")
    largo["grupo"] = largo["grupo"].map({"grandes": "5 grandes ligas", "otras": OTRAS})
    fig_abs = px.bar(largo, x="mundial", y="jugadores", color="grupo", text="jugadores",
                     color_discrete_map={"5 grandes ligas": "#257de0", OTRAS: "#c2c2c2"},
                     hover_data={"mundial": False, "grupo": True, "jugadores": True},
                     labels={"mundial": "", "jugadores": "Jugadores", "grupo": ""},
                     title="Número de jugadores en cada Mundial")
    fig_abs.update_yaxes(range=[0, 1300])
    fig_abs.update_layout(legend={"orientation": "h", "y": 1.08, "x": 0})
    c2.plotly_chart(fig_abs)

    # Para ver cuánto pesa la ampliación separamos las 32 selecciones con más jugadores en grandes
    # ligas de las otras 16. No sabemos qué 32 selecciones habrían ido a un Mundial sin ampliar, así
    # que esto es el caso más favorable (un máximo), no lo que habría pasado de verdad.
    mejores32 = en_grandes_sel.sort_values(ascending=False).head(32).sum()
    resto16 = len(en_grandes) - mejores32
    sin_ninguno = (en_grandes_sel == 0).sum()

    with st.expander("Comprobaciones con el Excel del Bloque 1"):
        st.markdown(
            f"- De los {miles(len(jugadores))} jugadores del Excel hemos emparejado por nombre con la API "
            f"{miles(len(emparejados))} ({len(emparejados) / len(jugadores) * 100:.0f} %). Los que faltan son sobre "
            f"todo de selecciones donde las dos fuentes escriben los nombres de forma muy distinta (Jordania, Irak, "
            f"Estados Unidos, Egipto, Arabia Saudí y Catar). Además, en varias selecciones (por ejemplo Argentina, "
            f"Austria, Brasil, Canadá, Marruecos o Países Bajos) la lista de 26 de la API y la del Excel se "
            f"diferencian en algún jugador.\n"
            f"- Entre los emparejados hay {len(emp_grandes)} de grandes ligas y {jugaron_grandes} de ellos "
            f"({jugaron_grandes / len(emp_grandes) * 100:.0f} %) jugaron al menos un partido del Mundial.\n"
            f"- En la tabla se puede comparar el club que da la API con el club del Excel (columna club_jugador) "
            f"para los jugadores de grandes ligas. Coinciden en todos menos uno (Keito Nakamura: Reims en el Excel "
            f"y Rennes en la API), así que el cruce por id es fiable. En el otro sentido, hay algún jugador con "
            f"club de gran liga en el Excel que la API no trae en la plantilla de ese club, así que el total de "
            f"485 puede quedarse corto en unos pocos jugadores.")
        comprobar = emp_grandes[["nombre_jugador", "seleccion_nacional", "club_jugador", "club_api", "liga",
                                 "partidos_jugados"]]
        comprobar.columns = ["Jugador", "Selección", "Club (Excel)", "Club (API)", "Liga", "Partidos jugados"]
        st.dataframe(comprobar.sort_values(["Selección", "Jugador"]), hide_index=True)

    st.markdown(f"""
**Conclusiones**
- De los {miles(total_ligas)} jugadores de las cinco grandes ligas, {len(en_grandes)} estuvieron en el Mundial 2026. Son el
  {num(len(en_grandes) / len(mundial) * 100)} % de los 1.248 jugadores del torneo.
- La liga más representada es con diferencia la Premier League (159 jugadores), seguida de la Bundesliga (102),
  LaLiga (80), la Ligue 1 (78) y la Serie A (66).
- El reparto por selección es muy desigual. España, Inglaterra y Alemania tienen 25 de sus 26 jugadores en grandes
  ligas y Francia 24, mientras que {sin_ninguno} selecciones (Curazao, Irán, Irak, Panamá y Catar) no tienen ninguno
  y otras 6 solo tienen uno.
- Sí ha habido impacto de la ampliación: el porcentaje baja del 52,3 % (2018) y el 50,2 % (2022) al
  {num(len(en_grandes) / len(mundial) * 100)} % en 2026, aunque en número hay más jugadores de grandes ligas que en
  los dos Mundiales anteriores ({len(en_grandes)} frente a 385 y 417). De 2018 a 2022 el total de jugadores ya subió de
  736 a 831 porque las listas pasaron de 23 a 26 jugadores, y el porcentaje casi no cambió.
- La bajada se debe a las selecciones que entran con la ampliación y no a que las grandes ligas pesen menos: las 32
  selecciones con más jugadores en grandes ligas suman {mejores32} de 832 ({num(mejores32 / 832 * 100)} %), y las otras 16
  solo aportan {resto16} de 416 ({num(resto16 / 416 * 100)} %). Es el caso más favorable, porque no sabemos qué 32
  selecciones se habrían clasificado, pero enseña que el porcentaje se hunde por abajo.
- También se nota en los resultados: en las selecciones eliminadas en la fase de grupos solo el 12,7 % de los
  jugadores está en una gran liga y en las cuatro semifinalistas el 90,4 %. No sube en todas las rondas (46,2 % en
  las eliminadas en dieciseisavos y 33,7 % en las de octavos), pero la diferencia entre los extremos es enorme.
""")
    # Conclusiones (para quien lea solo el código):
    # - 485 de los 1.248 jugadores del Mundial (38,9 %) juegan en una de las cinco grandes ligas.
    #   Premier 159, Bundesliga 102, LaLiga 80, Ligue 1 78 y Serie A 66.
    # - En 2018 eran el 52,3 % y en 2022 el 50,2 %. La bajada viene de la ampliación a 48
    #   selecciones: las 32 selecciones con más jugadores en grandes ligas suman 457 de 832 (54,9 %)
    #   y las otras 16 solo 28 de 416 (6,7 %).
    # - Las plantillas de la API incluyen a todos los jugadores inscritos durante la temporada
    #   (también canteranos), por eso las ligas suman 3.232 jugadores. Si un jugador cambió de liga
    #   en el mercado de invierno la API lo da en una sola, así que no se cuenta dos veces.


# =============================================================================
# EJERCICIOS 6 y 7. Estadios del Mundial en el mapa
# =============================================================================
with pestana_mapa:
    st.header("Estadios del Mundial 2026")

    opciones = ["Todas las rondas"] + list(RONDAS.values())
    ronda_elegida = st.selectbox("Ronda", opciones)

    # Partidos y goles de cada estadio. Los goles son los del marcador (90 minutos y prórroga);
    # los de las tandas de penaltis no cuentan como goles del partido.
    partidos["goles"] = partidos["marcador_local"] + partidos["marcador_visitante"]
    totales = partidos.groupby("estadio").agg(partidos=("goles", "size"), goles=("goles", "sum"))

    if ronda_elegida == "Todas las rondas":
        de_la_ronda = partidos
    else:
        de_la_ronda = partidos[partidos["ronda_es"] == ronda_elegida]
    resumen = de_la_ronda.groupby("estadio").agg(partidos=("goles", "size"), goles=("goles", "sum"))

    # Unimos con las coordenadas. Con how="left" se quedan los 16 estadios aunque en la ronda
    # elegida no tengan partidos; en ese caso ponemos 0.
    mapa = estadios.merge(resumen, on="estadio", how="left")
    mapa[["partidos", "goles"]] = mapa[["partidos", "goles"]].fillna(0).astype(int)
    mapa["goles_por_partido"] = (mapa["goles"] / mapa["partidos"]).round(2)
    con_partidos = mapa[mapa["partidos"] > 0]
    sin_partidos = mapa[mapa["partidos"] == 0]

    # Si OpenStreetMap no hubiera encontrado algún estadio lo avisamos en vez de quitarlo sin más
    if estadios["latitud"].isna().any():
        st.warning("No se han encontrado las coordenadas de: "
                   + ", ".join(estadios[estadios["latitud"].isna()]["nombre_busqueda"]))

    m1, m2, m3 = st.columns(3)
    m1.metric("Estadios con partidos", len(con_partidos))
    m2.metric("Partidos", int(mapa["partidos"].sum()))
    m3.metric("Goles", int(mapa["goles"].sum()))

    # Mapa de burbujas: el tamaño es el número de partidos y el color el número de goles.
    #   - Tamaño: la escala es la misma en todas las rondas (la burbuja más grande son los 9 partidos
    #     del estadio con más partidos del Mundial), para que se vea que en una eliminatoria cada
    #     estadio tiene 1 o 2 partidos. px.scatter_geo dibuja con size_max la burbuja más grande de
    #     los datos que recibe, así que ajustamos size_max al máximo de la ronda. El área de la
    #     burbuja es proporcional al valor, por eso se usa la raíz cuadrada.
    #   - Color: va de 0 al máximo de goles de un estadio en la ronda elegida. Si usáramos siempre
    #     el máximo de todo el Mundial (30 goles), en una ronda suelta, donde un estadio tiene como
    #     mucho 10 goles, todas las burbujas saldrían del mismo color claro y no se distinguirían.
    #     El máximo de la escala va escrito en el título para que no haya confusión.
    TAM_MAX = 34
    tam = TAM_MAX * (con_partidos["partidos"].max() / totales["partidos"].max()) ** 0.5
    tope_goles = int(con_partidos["goles"].max())
    fig_mapa = px.scatter_geo(con_partidos, lat="latitud", lon="longitud", size="partidos", color="goles",
                              size_max=tam, scope="north america", hover_name="nombre_busqueda",
                              color_continuous_scale=["#cce3fd", "#519ced", "#0e3d7e"],
                              range_color=[0, tope_goles],
                              hover_data={"latitud": False, "longitud": False, "ciudad_partido": True,
                                          "partidos": True, "goles": True, "goles_por_partido": True},
                              labels={"ciudad_partido": "Ciudad", "partidos": "Partidos", "goles": "Goles",
                                      "goles_por_partido": "Goles por partido"},
                              title=(f"Partidos (tamaño) y goles (color, de 0 a {tope_goles}) por estadio - "
                                     f"{ronda_elegida}"),
                              height=650)
    fig_mapa.update_traces(marker={"line": {"color": "#191919", "width": 1}, "opacity": 0.9},
                           name="Estadio con partidos", showlegend=True)
    # Los estadios sin partidos en esa ronda se dejan como un punto gris para no perder la referencia
    fig_mapa.add_scattergeo(lat=sin_partidos["latitud"], lon=sin_partidos["longitud"],
                            text=sin_partidos["nombre_busqueda"] + " (" + sin_partidos["ciudad_partido"] + ")",
                            hovertemplate="%{text}<br>Sin partidos en esta ronda<extra></extra>",
                            mode="markers", marker={"size": 7, "color": "#9c9c9c", "symbol": "x"},
                            name="Estadio sin partidos en esta ronda", showlegend=True)
    # Encuadramos el mapa en la zona donde están los estadios (de México a Canadá)
    # y damos color a la tierra, al mar y a las fronteras para que se distingan bien los tres países
    fig_mapa.update_geos(lataxis_range=[13, 57], lonaxis_range=[-132, -58], showcountries=True,
                         countrycolor="#666666", showsubunits=True, subunitcolor="#c2c2c2",
                         showland=True, landcolor="#e7e7e7", showocean=True, oceancolor="#f3f8fd",
                         coastlinecolor="#9c9c9c", showlakes=False)
    # dtick hace que la barra de color solo marque goles enteros
    fig_mapa.update_layout(legend={"orientation": "h", "y": 1.0, "x": 0},
                           coloraxis_colorbar={"title": "Goles", "dtick": max(1, tope_goles // 6)},
                           margin={"l": 0, "r": 0, "b": 0}, separators=",.")
    # scrollZoom=False para que al bajar por la página con la rueda del ratón no cambie el zoom del mapa
    st.plotly_chart(fig_mapa, config={"scrollZoom": False})
    st.caption("Tamaño: misma escala en todas las rondas (la burbuja más grande del Mundial son 9 partidos), por eso "
               "en una eliminatoria las burbujas son pequeñas. Color: de 0 al máximo de goles de un estadio en la "
               "ronda elegida. Los valores exactos salen al pasar el ratón y en la tabla de abajo.")

    st.subheader("Coordenadas obtenidas de OpenStreetMap")
    tabla_estadios = mapa[["nombre_busqueda", "ciudad_partido", "pais_partido", "latitud", "longitud",
                           "pais_correcto", "partidos", "goles"]].sort_values("partidos", ascending=False)
    tabla_estadios.columns = ["Estadio", "Ciudad", "País", "Latitud", "Longitud", "País comprobado",
                              "Partidos", "Goles"]
    st.dataframe(tabla_estadios, hide_index=True)

    st.markdown("""
**Conclusiones**
- OpenStreetMap ha devuelto las coordenadas de los 16 estadios y en los 16 el país coincide con el del Excel.
- Los estadios con más partidos son el de Nueva York/Nueva Jersey (MetLife) y el de Miami (Hard Rock), con 9 cada
  uno. El de Miami es además el de más goles (30), seguido de Boston y Los Ángeles (28).
- Estados Unidos concentra el torneo: 11 de los 16 estadios y 82 de los 104 partidos. Guadalajara es el estadio
  con menos partidos (2).
- Con el selector se ve cómo el torneo se va quedando en menos estadios: la fase de grupos se juega en los 16 y
  desde los cuartos de final solo en estadios de Estados Unidos.
""")
    # Conclusiones (para quien lea solo el código):
    # - Los 16 estadios tienen coordenadas y están en el país que dice el Excel.
    # - MetLife y Hard Rock son los estadios con más partidos (9) y Hard Rock el de más goles (30).
