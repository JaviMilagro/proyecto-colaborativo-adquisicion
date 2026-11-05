# Proyecto Mundial 2026 - Bloque 2
# Adquisición y Visualización de Datos
# Tres análisis con Plotly y Streamlit sobre los Excel que salen del Bloque 1
#
# Para ejecutarlo:
#   python -m streamlit run bloque_2.py
# Los tres Excel del Bloque 1 tienen que estar en la misma carpeta que este script.

import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(
    page_title="Mundial 2026",
    layout="wide"
)

st.title("Análisis del Mundial 2026")


# =============================================================================
# CARGA Y PREPARACIÓN DE LOS DATOS DEL BLOQUE 1
# =============================================================================

@st.cache_data  # los Excel solo se leen una vez, no cada vez que se mueve un selector
def cargar_datos():
    partidos = pd.read_excel("partidosWC26.xlsx")
    eventos = pd.read_excel("eventosWC26.xlsx")
    jugadores = pd.read_excel("jugadoresWC2026.xlsx")
    return partidos, eventos, jugadores


partidos, eventos, jugadores = cargar_datos()

# Nombre de cada partido para mostrarlo en los gráficos, por ejemplo "Mexico - South Africa (11/06)"
partidos["nombre_partido"] = (partidos["seleccion_local"] + " - " + partidos["seleccion_visitante"]
                              + " (" + partidos["fecha_partido"].dt.strftime("%d/%m") + ")")

# Las rondas en orden, para poder filtrarlas con un slider (1 = grupos, 7 = final)
rondas = ["Group Stage", "Round of 32", "Round of 16", "Quarter-finals",
          "Semi-finals", "Third-place match", "Final"]
partidos["num_ronda"] = partidos["ronda"].map({r: i + 1 for i, r in enumerate(rondas)})

# A cada evento le añadimos los datos de su partido
eventos = eventos.merge(
    partidos[["index_partido", "nombre_partido", "ronda", "num_ronda", "prorroga",
              "seleccion_local", "seleccion_visitante", "arbitro_partido"]],
    on="index_partido", how="left")

selecciones = sorted(partidos["seleccion_local"].unique())
posiciones = ["GK", "DEF", "MID", "FWD"]
tipos_evento = sorted(eventos["tipo_evento"].unique())

# Puesto de cada jugador en el ranking de valor de mercado (1 = el más caro)
jugadores["ranking_valor"] = jugadores["valor_mercado"].rank(ascending=False, method="min").astype(int)