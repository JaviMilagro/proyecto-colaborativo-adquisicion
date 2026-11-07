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

# -----------------------------------------------------------------------------
# Ejercicio 2. Densidad de eventos a lo largo del partido (mapa de calor)
# -----------------------------------------------------------------------------
st.sidebar.header("Ejercicio 2")

tipo_elegido = st.sidebar.selectbox(
    "Tipo de evento",
    options=["Todos"] + tipos_evento,
    index=1 + tipos_evento.index("Goal")
)
ronda_min, ronda_max = st.sidebar.slider(
    "Rondas (1 = grupos, 7 = final)",
    min_value=1,
    max_value=7,
    value=(1, 7)
)
tamano = st.sidebar.slider(
    "Tamaño del intervalo (minutos)",
    min_value=5,
    max_value=15,
    value=15,
    step=5
)

st.subheader(f"2. Densidad de eventos: {tipo_elegido}, rondas de {rondas[ronda_min - 1]} a {rondas[ronda_max - 1]}")

# Quitamos los penaltis de la tanda porque están todos en el minuto 121 y no son tiempo de juego
vista = eventos[~eventos["tipo_evento"].str.startswith("Penalty Shootout")
                & eventos["num_ronda"].between(ronda_min, ronda_max)].copy()
if tipo_elegido != "Todos":
    vista = vista[vista["tipo_evento"] == tipo_elegido]

# Agrupamos los minutos en intervalos y contamos los eventos de cada intervalo y tipo.
# La tabla tiene un tipo de evento por fila y un intervalo por columna (los huecos son 0)
vista["intervalo"] = (vista["minuto_evento"] - 1) // tamano * tamano + tamano
densidad = pd.crosstab(vista["tipo_evento"], vista["intervalo"])
densidad.columns = [f"{c - tamano + 1}-{c}" for c in densidad.columns]

# Mapa de calor: cada celda es un intervalo de un tipo de evento y el color indica cuántos hay
fig2 = px.imshow(
    densidad,
    text_auto=True,
    aspect="auto",
    color_continuous_scale="YlOrRd",
    title=f"Eventos por intervalo de {tamano} minutos",
    labels={
        "x": "Minutos del partido",
        "y": "Tipo de evento",
        "color": "Eventos"
    }
)
st.plotly_chart(fig2)

# Primera parte, segunda parte y prórroga.
# Los minutos > 90 en partidos sin prórroga son descuento de la segunda parte
primera = (vista["minuto_evento"] <= 45).sum()
segunda = (vista["minuto_evento"].between(46, 90)
           | ((vista["minuto_evento"] > 90) & (vista["prorroga"] == "NO"))).sum()
prorroga = ((vista["minuto_evento"] > 90) & (vista["prorroga"] == "SI")).sum()

c1, c2, c3 = st.columns(3)
c1.metric("Primera parte", primera)
c2.metric("Segunda parte", segunda)
c3.metric("Prórroga", prorroga)

# Conclusiones (goles, todas las rondas, intervalos de 15 minutos):
# - El intervalo con más goles es el 76-90 (74 goles) y hay otro pico antes del descanso (31-45).
# - En la segunda parte hay más goles que en la primera (172 frente a 126), así que las segundas
#   partes son más "entretenidas".
# - En la prórroga hay pocos eventos porque solo 9 partidos llegaron a ella.

# -----------------------------------------------------------------------------
# Ejercicio 3. Eventos a favor y en contra de una selección
# -----------------------------------------------------------------------------
st.sidebar.header("Ejercicio 3")

seleccion = st.sidebar.selectbox(
    "Selección",
    options=selecciones,
    index=selecciones.index("Spain")
)

st.subheader(f"3. Eventos a favor y en contra de {seleccion}")

# Todos los eventos de los partidos de la selección.
# Si el jugador es de la selección el evento es "A favor" y si es del rival "En contra"
ev_sel = eventos[(eventos["seleccion_local"] == seleccion) | (eventos["seleccion_visitante"] == seleccion)].copy()
ev_sel["lado"] = "En contra"
ev_sel.loc[ev_sel["seleccion_evento"] == seleccion, "lado"] = "A favor"

c1, c2, c3 = st.columns(3)
c1.metric("Partidos", ev_sel["index_partido"].nunique())
c2.metric("Goles a favor", ((ev_sel["lado"] == "A favor") & (ev_sel["tipo_evento"] == "Goal")).sum())
c3.metric("Goles en contra", ((ev_sel["lado"] == "En contra") & (ev_sel["tipo_evento"] == "Goal")).sum())

conteo_sel = ev_sel.groupby(["lado", "tipo_evento"], as_index=False).agg(eventos=("index_evento", "count"))

# Gráfico circular en dos niveles (sunburst): el anillo interior separa a favor y en contra,
# y el exterior reparte cada lado por tipo de evento. En el hover se ve el número exacto.
fig3 = px.sunburst(
    conteo_sel,
    path=["lado", "tipo_evento"],
    values="eventos",
    color="lado",
    color_discrete_map={"A favor": "#2ca02c", "En contra": "#d62728"},
    title=f"Eventos de {seleccion} en el Mundial: a favor y en contra"
)
fig3.update_traces(textinfo="label+value")

# Como apoyo, el mismo reparto en barras para comparar los tipos de evento de un vistazo
fig3b = px.bar(
    conteo_sel,
    x="tipo_evento",
    y="eventos",
    color="lado",
    barmode="group",
    color_discrete_map={"A favor": "#2ca02c", "En contra": "#d62728"},
    category_orders={"lado": ["A favor", "En contra"]},
    title=f"Eventos de {seleccion} por tipo",
    labels={
        "tipo_evento": "Tipo de evento",
        "eventos": "Eventos",
        "lado": ""
    }
)

c1, c2 = st.columns(2)
c1.plotly_chart(fig3)
c2.plotly_chart(fig3b)

# Nota: en el dataset de eventos no hay goles en propia puerta como tipo aparte, así que todos
# los goles cuentan para la selección del jugador que los marca.

# =============================================================================
# ANÁLISIS 2. Rendimiento de jugadores clave
# =============================================================================
st.header("Análisis 2. Rendimiento de jugadores clave")

# -----------------------------------------------------------------------------
# Ejercicio 4. Valor de mercado frente a calificación media
# -----------------------------------------------------------------------------
st.sidebar.header("Ejercicio 4")

sel4 = st.sidebar.selectbox(
    "Selección",
    options=["Todas"] + selecciones,
    index=0,
    key="sel4"
)
pj_min, pj_max = st.sidebar.slider(
    "Partidos jugados",
    min_value=1,
    max_value=int(jugadores["partidos_jugados"].max()),
    value=(1, int(jugadores["partidos_jugados"].max())),
    key="pj4"
)
pos4 = st.sidebar.selectbox(
    "Posición",
    options=["Todas"] + posiciones,
    index=0,
    key="pos4"
)

# Solo jugadores con al menos 180 minutos
vista4 = jugadores[(jugadores["minutos_jugados"] >= 180)
                   & jugadores["partidos_jugados"].between(pj_min, pj_max)]
if sel4 != "Todas":
    vista4 = vista4[vista4["seleccion_nacional"] == sel4]
if pos4 != "Todas":
    vista4 = vista4[vista4["posicion"] == pos4]

texto_sel4 = "todas las selecciones" if sel4 == "Todas" else sel4
texto_pos4 = "todas las posiciones" if pos4 == "Todas" else pos4
st.subheader(f"4. Valor de mercado y calificación media ({texto_sel4}, {texto_pos4})")

c1, c2 = st.columns(2)
c1.metric("Jugadores", len(vista4))
if len(vista4) > 2:
    c2.metric("Correlación", f"{vista4['valor_mercado'].corr(vista4['calificacion_media']):.2f}")

fig4 = px.scatter(
    vista4,
    x="valor_mercado",
    y="calificacion_media",
    color="posicion",
    hover_data=["nombre_jugador", "seleccion_nacional", "club_jugador", "partidos_jugados", "minutos_jugados"],
    category_orders={"posicion": posiciones},
    title="Valor de mercado y calificación media (180 minutos o más)",
    labels={
        "valor_mercado": "Valor de mercado (M€)",
        "calificacion_media": "Calificación media",
        "posicion": "Posición",
        "nombre_jugador": "Jugador",
        "seleccion_nacional": "Selección",
        "club_jugador": "Club",
        "partidos_jugados": "Partidos",
        "minutos_jugados": "Minutos"
    }
)
st.plotly_chart(fig4)

# Conclusiones:
# - Con los 537 jugadores con 180 minutos o más la correlación es 0.32: positiva pero débil.
#   Los jugadores caros suelen tener algo mejor nota, pero el valor explica poco de la calificación.
# - Por posiciones es más fuerte en delanteros (0.41) y más débil en porteros (0.18).
# - Hay muchos jugadores baratos con notas por encima de 7.

# -----------------------------------------------------------------------------
# Ejercicio 5. Métricas por minuto y top 15
# -----------------------------------------------------------------------------
st.sidebar.header("Ejercicio 5")

metricas = ["goles/minuto", "goles+asistencias/minuto", "asistencias/minuto", "goles_concedidos/minuto",
            "tarjetas_amarillas/minuto", "tarjetas_rojas/minuto", "metrica_agregada"]
metrica = st.sidebar.selectbox(
    "Métrica",
    options=metricas,
    index=len(metricas) - 1
)
min_minutos = st.sidebar.slider(
    "Minutos mínimos jugados",
    min_value=30,
    max_value=600,
    value=180,
    step=30
)

# Ponemos un mínimo de minutos porque si no un jugador que marca en su único minuto sale el primero
j5 = jugadores[jugadores["minutos_jugados"] >= min_minutos].copy()
# Los goles concedidos solo son de porteros; en el resto se toman como 0
j5["goles_concedidos"] = j5["goles_concedidos"].fillna(0)

j5["goles/minuto"] = j5["goles"] / j5["minutos_jugados"]
j5["goles+asistencias/minuto"] = (j5["goles"] + j5["asistencias"]) / j5["minutos_jugados"]
j5["asistencias/minuto"] = j5["asistencias"] / j5["minutos_jugados"]
j5["goles_concedidos/minuto"] = j5["goles_concedidos"] / j5["minutos_jugados"]
j5["tarjetas_amarillas/minuto"] = j5["tarjetas_amarillas"] / j5["minutos_jugados"]
j5["tarjetas_rojas/minuto"] = j5["tarjetas_rojas"] / j5["minutos_jugados"]

# Métrica agregada: lo bueno suma y lo malo resta. El gol es lo que más pesa, la asistencia algo
# menos, y las tarjetas y los goles concedidos restan (la roja más que la amarilla porque deja al
# equipo con 10). Se multiplica por 90 para que quede como "por partido".
j5["metrica_agregada"] = (1.0 * j5["goles/minuto"]
                          + 0.5 * j5["goles+asistencias/minuto"]
                          + 0.5 * j5["asistencias/minuto"]
                          - 0.5 * j5["goles_concedidos/minuto"]
                          - 0.2 * j5["tarjetas_amarillas/minuto"]
                          - 1.0 * j5["tarjetas_rojas/minuto"]) * 90

# En las métricas malas el mejor es el que tiene el valor más bajo
if metrica in ["goles_concedidos/minuto", "tarjetas_amarillas/minuto", "tarjetas_rojas/minuto"]:
    if metrica == "goles_concedidos/minuto":
        j5 = j5[j5["posicion"] == "GK"]  # solo tiene sentido para porteros
    top = j5.sort_values(metrica).head(15)
    top = top.sort_values(metrica, ascending=False)
else:
    top = j5.sort_values(metrica, ascending=False).head(15)
    top = top.sort_values(metrica)

# El puesto en el ranking de valor va en el nombre, por ejemplo "Kylian Mbappe (3º en valor)"
top["jugador"] = top["nombre_jugador"] + " (" + top["ranking_valor"].astype(str) + "º en valor)"

st.subheader(f"5. Top 15 en {metrica} (mínimo {min_minutos} minutos)")

c1, c2 = st.columns(2)
c1.metric("Jugadores del top 15 entre los 100 más caros", (top["ranking_valor"] <= 100).sum())
c2.metric("Mejor puesto en valor del top 15", f"{top['ranking_valor'].min()}º")

# Barras horizontales ordenadas por la métrica (el mejor arriba). Sin category_orders Plotly
# agruparía los jugadores por posición y se perdería el orden del ranking
fig5 = px.bar(
    top,
    x=metrica,
    y="jugador",
    color="posicion",
    orientation="h",
    hover_data=["seleccion_nacional", "minutos_jugados", "goles", "asistencias", "valor_mercado"],
    category_orders={"jugador": top["jugador"].tolist()[::-1], "posicion": posiciones},
    title=f"Top 15 en {metrica} y su puesto en el ranking de valor de mercado",
    labels={
        "jugador": "Jugador",
        "posicion": "Posición",
        metrica: metrica,
        "seleccion_nacional": "Selección",
        "minutos_jugados": "Minutos",
        "goles": "Goles",
        "asistencias": "Asistencias",
        "valor_mercado": "Valor (M€)"
    }
)
fig5.update_layout(height=550)
st.plotly_chart(fig5)

# Conclusiones (métrica agregada, mínimo 180 minutos):
# - En el top 15 salen estrellas como Mbappé, Haaland o Messi, pero también jugadores con poco valor
#   de mercado que aprovecharon muy bien sus minutos. Solo 7 de los 15 están entre los 100 más caros.
# - Por eso los jugadores más valiosos no siempre coinciden con los que mejor rendimiento han dado.
# - Si se baja el mínimo de minutos el top se llena de suplentes con un gol, por eso hace falta el mínimo.

# -----------------------------------------------------------------------------
# Ejercicio 6. Minutos jugados, calificación media y valor de mercado
# -----------------------------------------------------------------------------
st.sidebar.header("Ejercicio 6")

sel6 = st.sidebar.selectbox(
    "Selección",
    options=["Todas"] + selecciones,
    index=0,
    key="sel6"
)
pos6 = st.sidebar.selectbox(
    "Posición",
    options=["Todas"] + posiciones,
    index=0,
    key="pos6"
)

# Solo los que han jugado, porque los que no han jugado no tienen calificación
j6 = jugadores[jugadores["minutos_jugados"] > 0].copy()
if sel6 != "Todas":
    j6 = j6[j6["seleccion_nacional"] == sel6]
if pos6 != "Todas":
    j6 = j6[j6["posicion"] == pos6]
j6["ha_marcado"] = "No ha marcado"
j6.loc[j6["goles"] > 0, "ha_marcado"] = "Ha marcado"

texto_sel6 = "todas las selecciones" if sel6 == "Todas" else sel6
texto_pos6 = "todas las posiciones" if pos6 == "Todas" else pos6
st.subheader(f"6. Minutos, calificación y valor de mercado ({texto_sel6}, {texto_pos6})")

fig6 = px.scatter(
    j6,
    x="minutos_jugados",
    y="calificacion_media",
    color="ha_marcado",
    size="valor_mercado",
    size_max=40,
    hover_data=["nombre_jugador", "seleccion_nacional", "posicion", "goles", "valor_mercado"],
    color_discrete_map={"Ha marcado": "#ff7f0e", "No ha marcado": "#1f77b4"},
    category_orders={"ha_marcado": ["Ha marcado", "No ha marcado"]},
    title="Minutos jugados, calificación media y valor de mercado (tamaño de la burbuja)",
    labels={
        "minutos_jugados": "Minutos jugados",
        "calificacion_media": "Calificación media",
        "ha_marcado": "",
        "valor_mercado": "Valor (M€)",
        "nombre_jugador": "Jugador",
        "seleccion_nacional": "Selección",
        "posicion": "Posición",
        "goles": "Goles"
    }
)
st.plotly_chart(fig6)

# Sobrerrendimiento: están en el 25 % más barato y en el 10 % con mejor nota
# Infrarrendimiento: están en el 10 % más caro y por debajo de la nota mediana
# (solo jugadores con 180 minutos o más; los cortes de valor son de todo el Mundial y los de nota
# del grupo que se está viendo)
j6_180 = j6[j6["minutos_jugados"] >= 180]
sobre = j6_180[(j6_180["valor_mercado"] <= jugadores["valor_mercado"].quantile(0.25))
               & (j6_180["calificacion_media"] >= j6_180["calificacion_media"].quantile(0.9))]
infra = j6_180[(j6_180["valor_mercado"] >= jugadores["valor_mercado"].quantile(0.9))
               & (j6_180["calificacion_media"] <= j6_180["calificacion_media"].median())]
columnas = ["nombre_jugador", "seleccion_nacional", "posicion", "valor_mercado", "calificacion_media", "goles"]

c1, c2 = st.columns(2)
c1.metric("Casos de sobrerrendimiento", len(sobre))
c2.metric("Casos de infrarrendimiento", len(infra))
c1.dataframe(sobre[columnas].sort_values("calificacion_media", ascending=False))
c2.dataframe(infra[columnas].sort_values("valor_mercado", ascending=False))

# Conclusiones:
# - Los que han marcado tienden a estar en la parte alta: marcar sube mucho la calificación.
# - Hay burbujas grandes (jugadores caros) con muchos minutos y notas medias: infrarrendimiento.
# - Y burbujas pequeñas con notas altas: sobrerrendimiento (las tablas de debajo del gráfico).

# =============================================================================
# ANÁLISIS 3. Impacto arbitral
# =============================================================================
st.header("Análisis 3. Impacto arbitral")

# Contamos cada tipo de evento por partido. Los partidos sin eventos de un tipo no salen en el
# conteo, por eso hacemos el merge desde partidos y rellenamos con 0
conteo = eventos.groupby(["index_partido", "tipo_evento"]).size().unstack(fill_value=0).reset_index()
p3 = partidos.merge(conteo, on="index_partido", how="left")
for col in ["Goal", "Yellow Card", "Red Card", "VAR Review"]:
    p3[col] = p3[col].fillna(0)
p3["tarjetas"] = p3["Yellow Card"] + p3["Red Card"]


# -----------------------------------------------------------------------------
# Ejercicio 7. Tarjetas por partido según la ronda
# -----------------------------------------------------------------------------
st.subheader("7. Tarjetas por partido según la ronda")

# Box plot de tarjetas por partido para cada ronda. Con points="all" se pinta además cada
# partido como un punto, y en el hover se ve qué partido es y quién lo arbitró
fig7 = px.box(
    p3,
    x="ronda",
    y="tarjetas",
    color="ronda",
    points="all",
    hover_data=["nombre_partido", "arbitro_partido", "Yellow Card", "Red Card"],
    category_orders={"ronda": rondas},
    title="Distribución de tarjetas por partido en cada ronda",
    labels={
        "tarjetas": "Tarjetas por partido",
        "ronda": "Ronda",
        "nombre_partido": "Partido",
        "arbitro_partido": "Árbitro",
        "Yellow Card": "Amarillas",
        "Red Card": "Rojas"
    }
)
fig7.update_layout(showlegend=False)
st.plotly_chart(fig7)

resumen_ronda = p3.groupby("num_ronda").agg(
    ronda=("ronda", "first"),
    partidos=("tarjetas", "count"),
    media=("tarjetas", "mean"),
    mediana=("tarjetas", "median"),
    maximo=("tarjetas", "max")
).round(2)
st.dataframe(resumen_ronda)

# Conclusiones:
# - La mediana está entre 2 y 3 tarjetas por partido en casi todas las rondas, así que no se ve
#   un cambio claro de criterio al avanzar la competición.
# - La final es el partido con más tarjetas (8) pero es un solo partido, igual que el tercer puesto (0),
#   así que no se pueden sacar conclusiones generales de esas rondas.


# -----------------------------------------------------------------------------
# Ejercicio 8. Índice de Intervención Arbitral
# -----------------------------------------------------------------------------
st.sidebar.header("Ejercicio 8")

ronda_min8, ronda_max8 = st.sidebar.slider(
    "Rondas (1 = grupos, 7 = final)",
    min_value=1,
    max_value=7,
    value=(1, 7),
    key="rondas8"
)
sel8 = st.sidebar.selectbox(
    "Selección",
    options=["Todas"] + selecciones,
    index=0,
    key="sel8"
)

# Índice por partido: amarilla = 1, roja = 3, revisión VAR = 1, gol = 0.2
p3["indice"] = p3["Yellow Card"] * 1 + p3["Red Card"] * 3 + p3["VAR Review"] * 1 + p3["Goal"] * 0.2

# El partido 53 (Scotland - Brazil) tiene el árbitro "Desconocido" desde el Bloque 1, así que no se
# puede atribuir a ningún árbitro y lo dejamos fuera de este ejercicio
vista8 = p3[p3["num_ronda"].between(ronda_min8, ronda_max8) & (p3["arbitro_partido"] != "Desconocido")]
if sel8 != "Todas":
    vista8 = vista8[(vista8["seleccion_local"] == sel8) | (vista8["seleccion_visitante"] == sel8)]

texto_sel8 = "todas las selecciones" if sel8 == "Todas" else sel8
st.subheader(f"8. Índice de Intervención Arbitral ({texto_sel8})")

# Juntamos en una tabla los puntos de cada partido y la media de cada árbitro.
# La media se pinta con otro color y más grande para distinguirla
puntos = vista8[["arbitro_partido", "indice", "nombre_partido"]].copy()
puntos["tipo"] = "Partido"
puntos["tamano"] = 1

medias = vista8.groupby("arbitro_partido", as_index=False).agg(indice=("indice", "mean"))
medias["nombre_partido"] = "Media del árbitro"
medias["tipo"] = "Media"
medias["tamano"] = 3

grafico8 = pd.concat([puntos, medias])
# Ordenamos los árbitros por su media (el más severo arriba)
orden = medias.sort_values("indice", ascending=False)["arbitro_partido"].tolist()

fig8 = px.scatter(
    grafico8,
    x="indice",
    y="arbitro_partido",
    color="tipo",
    size="tamano",
    size_max=14,
    hover_data={"nombre_partido": True, "tamano": False, "indice": ":.2f"},
    category_orders={"arbitro_partido": orden, "tipo": ["Partido", "Media"]},
    title="Índice de cada partido y media de cada árbitro",
    labels={
        "indice": "Índice de Intervención Arbitral",
        "arbitro_partido": "Árbitro",
        "tipo": "",
        "nombre_partido": "Partido"
    }
)
# La altura crece con el número de árbitros para que se lean todos los nombres
fig8.update_layout(height=max(400, 22 * len(orden) + 150))
st.plotly_chart(fig8)

# Para una selección: árbitros más y menos severos y si alguno se repite
if sel8 != "Todas" and len(vista8) > 0:
    arb_sel = vista8.groupby("arbitro_partido").agg(
        partidos=("indice", "count"),
        indice_medio=("indice", "mean")
    ).sort_values("indice_medio", ascending=False).round(2)

    c1, c2, c3 = st.columns(3)
    c1.metric("Árbitro más severo", arb_sel.index[0])
    c2.metric("Árbitro menos severo", arb_sel.index[-1])
    c3.metric("Árbitros que repiten", (arb_sel["partidos"] > 1).sum())
    st.dataframe(arb_sel)

# Conclusiones:
# - La mayoría de árbitros tiene una media de entre 2 y 5 puntos por partido.
# - Los que más intervienen (Cristián Garay, Alejandro José Hernández) solo han pitado un partido,
#   así que su media depende de un único encuentro.
# - De los que han pitado varios partidos, Wilton Sampaio y Slavko Vincic son de los más severos,
#   y Drew Fischer y Clément Turpin de los menos.
# - El índice sube en las eliminatorias y sobre todo en la final, en parte porque hay más goles y VAR.
# - Por ejemplo, con España el más severo fue Slavko Vincic y Espen Eskås le pitó más de un partido.
