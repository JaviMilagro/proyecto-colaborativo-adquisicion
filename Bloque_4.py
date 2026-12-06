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

def leer_token():
    # el token no se escribe en el código: se lee del archivo .env, que no se sube al repositorio
    if os.path.exists(".env"):
        with open(".env", encoding="utf-8") as f:
            for linea in f:
                if linea.startswith("FOOTBALL_DATA_TOKEN="):
                    return linea.split("=", 1)[1].strip()
    return None


def plantillas(competicion, temporada):
    # Devuelve los equipos de una competición con sus plantillas.
    # Si la respuesta ya está guardada la leemos del disco y no gastamos ninguna llamada.
    ruta = os.path.join(CACHE_FUTBOL, f"teams_{competicion}_{temporada}.json")
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)

    token = leer_token()
    if token is None:
        st.error(f"Falta {ruta} y no hay token. Crea un archivo .env con FOOTBALL_DATA_TOKEN=tu_token")
        st.stop()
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
    jugadores = pd.read_excel("jugadoresWC26.xlsx")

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