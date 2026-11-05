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

# =============================================================================
# ANÁLISIS 1. Ventanas de partidos
# =============================================================================
st.header("Análisis 1. Ventanas de partidos")

# -----------------------------------------------------------------------------
# Ejercicio 1. Eventos de un partido
# -----------------------------------------------------------------------------
st.sidebar.header("Ejercicio 1")

nombre_elegido = st.sidebar.selectbox(
    "Partido",
    options=partidos.sort_values("index_partido")["nombre_partido"],
    index=0
)

datos_partido = partidos[partidos["nombre_partido"] == nombre_elegido].iloc[0]
num_partido = int(datos_partido["index_partido"])
ev_partido = eventos[eventos["index_partido"] == num_partido].sort_values("minuto_evento").copy()

st.subheader(f"1. Eventos del partido {datos_partido['nombre_partido']}")

c1, c2, c3 = st.columns(3)
c1.metric("Resultado", f"{datos_partido['marcador_local']} - {datos_partido['marcador_visitante']}")
c2.metric("Ronda", datos_partido["ronda"])
c3.metric("Eventos", len(ev_partido))

# Cada evento es una barra. En el eje horizontal va el minuto con el jugador, ordenado por tiempo,
# y el color es el tipo de evento. En el hover se ve el jugador, el minuto y la selección.
ev_partido["evento"] = ev_partido["minuto_evento"].astype(str) + "' " + ev_partido["nombre_jugador"]
ev_partido["n"] = 1
# Si no fijamos el orden, Plotly agrupa las categorías del eje X por color en vez de por minuto
orden_eventos = ev_partido["evento"].drop_duplicates().tolist()

fig1 = px.bar(
    ev_partido,
    x="evento",
    y="n",
    color="tipo_evento",
    hover_data={"nombre_jugador": True, "minuto_evento": True, "seleccion_evento": True,
                "evento": False, "n": False},
    category_orders={"evento": orden_eventos, "tipo_evento": tipos_evento},
    title="Eventos del partido por minuto",
    labels={
        "evento": "Minuto y jugador",
        "n": "Eventos",
        "tipo_evento": "Tipo de evento",
        "nombre_jugador": "Jugador",
        "minuto_evento": "Minuto",
        "seleccion_evento": "Selección"
    }
)
fig1.update_yaxes(dtick=1)
st.plotly_chart(fig1)

st.dataframe(ev_partido[["minuto_evento", "tipo_evento", "nombre_jugador", "seleccion_evento"]])