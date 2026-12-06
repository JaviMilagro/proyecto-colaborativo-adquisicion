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