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