# Proyecto Mundial 2026 - Bloque 1
# Adquisición y Visualización de Datos
# Limpieza y tratamiento de los datasets del Mundial para sacar partidos, eventos y jugadores

import re
from datetime import datetime

import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression

RUTA = "datasetsWC26/"


# 1. Importación y exploración inicial

# Algunos csv van separados con ; y otros con , y hay algunos con BOM (Byte Order Mark), por eso ponemos utf-8-sig
euro_fem_2001 = pd.read_csv(RUTA + "2001eurocopa_fem_stats.csv", sep=",", encoding="utf-8-sig")
match_lineups = pd.read_csv(RUTA + "2026match_lineups.csv", sep=";", encoding="utf-8-sig")
match_register = pd.read_csv(RUTA + "2026match_register.csv", sep=";", encoding="utf-8-sig")
national_teams = pd.read_csv(RUTA + "2026nationalteams.csv", sep=",", encoding="utf-8-sig")
player_stats = pd.read_csv(RUTA + "2026player_stats.csv", sep=";", encoding="utf-8-sig")
squads_players = pd.read_csv(RUTA + "2026squads_and_players.csv", sep=";", encoding="utf-8-sig")
referees = pd.read_csv(RUTA + "index_referees.csv", sep=";", encoding="utf-8-sig")
matches_mundial202 = pd.read_csv(RUTA + "matches_mundial202.csv", sep=",", encoding="utf-8-sig")
matches_mundial2026 = pd.read_csv(RUTA + "matches_mundial2026.csv", sep=";", encoding="utf-8-sig")
stages = pd.read_csv(RUTA + "tournament_stages.csv", sep=",", encoding="utf-8-sig")
venues = pd.read_csv(RUTA + "worldcup_venues.csv", sep=";", encoding="utf-8-sig")

datasets = {
    "eurocopa_fem_2001": euro_fem_2001,
    "match_lineups": match_lineups,
    "match_register": match_register,
    "national_teams": national_teams,
    "player_stats": player_stats,
    "squads_players": squads_players,
    "referees": referees,
    "matches_mundial202": matches_mundial202,
    "matches_mundial2026": matches_mundial2026,
    "stages": stages,
    "venues": venues,
}

for nombre, df in datasets.items():
    print(nombre)
    print(df.head())
    print("Dimensiones:", df.shape)
    print("Columnas:", df.columns.tolist())
    df.info()
    print()


# Función para ver de cada columna el tipo, los nulos y los valores únicos
def resumen(df):
    return pd.DataFrame({
        "dtype": df.dtypes.astype(str),
        "nulos": df.isna().sum(),
        "pct_nulos": df.isna().mean().mul(100).round(2),
        "n_unicos": df.nunique(dropna=False),
    })


for nombre, df in datasets.items():
    print("Resumen", nombre)
    print(resumen(df))
    print()

for nombre, df in datasets.items():
    print("Describe", nombre)
    print(df.describe(include="number").T)
    print()

# Miramos las columnas categóricas que nos interesan para ver si hay valores mal escritos
print("event_type")
print(match_register["event_type"].value_counts(dropna=False))
print()
print("confederation")
print(national_teams["confederation"].value_counts(dropna=False))
print()
print("group_letter")
print(national_teams["group_letter"].value_counts(dropna=False))
print()
print("position")
print(squads_players["position"].value_counts(dropna=False))
print()
print("result_type")
print(matches_mundial2026["result_type"].value_counts(dropna=False))
print()
print("clima")
print(matches_mundial2026["clima"].value_counts(dropna=False))
print()
print("stage_name")
print(stages["stage_name"].value_counts(dropna=False))
print()
print("country")
print(venues["country"].value_counts(dropna=False))

# Lo que sacamos de la exploración:
# - La Eurocopa femenina de 2001 y matches_mundial202 (Mundiales de 1930 a 2022) no son
#   del Mundial 2026, así que no los usamos.
# - match_lineups tampoco lo usamos porque no tiene ninguna de las columnas que piden.
# - national_teams, referees, stages y venues tienen filas repetidas, y en national_teams
#   hay equipos que no son selecciones (Real Madrid, Tibet...) sin team_id. Los quitamos
#   antes de hacer los merge porque si no se duplican filas.

national_teams = national_teams.drop_duplicates().dropna(subset=["team_id"])
national_teams["team_id"] = national_teams["team_id"].astype(int)
referees = referees.drop_duplicates()
stages = stages.drop_duplicates()
stages["stage_name"] = stages["stage_name"].str.strip()  # Quarter-finals tenía un espacio al final
venues = venues.drop_duplicates()


# 2. Creación de los DataFrames partidos, eventos y jugadores

# Cada uno sale de su dataset principal y en el apartado 3 le añadimos el resto de columnas
partidos = matches_mundial2026.copy()
eventos = match_register.copy()
jugadores = pd.merge(squads_players, player_stats, on="player_id", how="inner",
                     validate="one_to_one", suffixes=("", "_stats"))


# 3. Columnas y tipos de datos

# Partidos
# La ronda, el estadio y el árbitro los sacamos de las otras tablas
partidos = partidos.merge(stages[["stage_id", "stage_name"]], on="stage_id", how="left")
partidos = partidos.merge(venues[["venue_id", "stadium_name", "city", "country"]], on="venue_id", how="left")
partidos = partidos.merge(referees[["referee_id", "name"]], on="referee_id", how="left")

# Hay que cruzar dos veces con national_teams, una para el local y otra para el visitante
equipos = national_teams[["team_id", "team_name"]]
partidos = partidos.merge(equipos.rename(columns={"team_id": "home_team_id", "team_name": "seleccion_local"}),
                          on="home_team_id", how="left")
partidos = partidos.merge(equipos.rename(columns={"team_id": "away_team_id", "team_name": "seleccion_visitante"}),
                          on="away_team_id", how="left")

# Si hubo penaltis también hubo prórroga, por eso Penalties también es SI
partidos["prorroga"] = partidos["result_type"].isin(["AET", "Penalties"]).map({True: "SI", False: "NO"})

partidos = partidos.rename(columns={
    "match_id": "index_partido",
    "date": "fecha_partido",
    "stage_name": "ronda",
    "stadium_name": "estadio",
    "city": "ciudad_partido",
    "country": "pais_partido",
    "home_score": "marcador_local",
    "away_score": "marcador_visitante",
    "home_penalty_score": "penalty_local",
    "away_penalty_score": "penalty_visitante",
    "name": "arbitro_partido",
})

# Nos quedamos solo con las 13 columnas que pide el enunciado
cols_partidos = ["index_partido", "fecha_partido", "ronda", "estadio", "ciudad_partido", "pais_partido",
                 "seleccion_local", "seleccion_visitante", "marcador_local", "marcador_visitante",
                 "prorroga", "penalty_local", "penalty_visitante", "arbitro_partido"]
partidos = partidos[cols_partidos].set_index("index_partido")

# Jugadores
# El nombre lo cogemos de squads_players porque en player_stats las tildes salen mal (JosŽ en vez de José)
jugadores = jugadores.merge(equipos.rename(columns={"team_name": "seleccion_nacional"}),
                            on="team_id", how="left", validate="many_to_one")

jugadores = jugadores.rename(columns={
    "player_name": "nombre_jugador",
    "club_team": "club_jugador",
    "caps": "partidos_seleccion",
    "position": "posicion",
    "market_value_eur": "valor_mercado",  # está en millones
    "matches_played": "partidos_jugados",
    "minutes_played": "minutos_jugados",
    "goals": "goles",
    "assists": "asistencias",
    "shots": "tiros",
    "yellow_cards": "tarjetas_amarillas",
    "red_cards": "tarjetas_rojas",
    "saves": "paradas",
    "goals_conceded": "goles_concedidos",
    "average_rating": "calificacion_media",
})

cols_jugadores = ["nombre_jugador", "seleccion_nacional", "club_jugador", "partidos_seleccion", "posicion",
                  "valor_mercado", "partidos_jugados", "minutos_jugados", "goles", "asistencias", "tiros",
                  "tarjetas_amarillas", "tarjetas_rojas", "paradas", "goles_concedidos", "calificacion_media"]
# Guardamos los nombres de player_stats porque luego los necesitamos para los "Mc"
nombres_stats = jugadores[["nombre_jugador", "player_name_stats"]].copy()
jugadores = jugadores[cols_jugadores].set_index("nombre_jugador")

# Eventos
# La selección tiene que ser la del jugador (lo pone el enunciado) y no el team_id del evento.
# No es lo mismo en los goles en propia puerta, porque ahí el team_id es el del otro equipo
eventos = eventos.merge(
    squads_players[["player_id", "player_name", "team_id"]].rename(columns={"team_id": "team_jugador"}),
    on="player_id", how="left", validate="many_to_one")
eventos = eventos.merge(
    equipos.rename(columns={"team_id": "team_jugador", "team_name": "seleccion_evento"}),
    on="team_jugador", how="left", validate="many_to_one")

eventos = eventos.rename(columns={
    "event_id": "index_evento",
    "minute": "minuto_evento",
    "match_id": "index_partido",
    "player_name": "nombre_jugador",
    "event_type": "tipo_evento",
})
eventos = eventos[["index_evento", "minuto_evento", "index_partido",
                   "nombre_jugador", "tipo_evento", "seleccion_evento"]].set_index("index_evento")

# Los tipos (enteros, fechas...) los ponemos al final, en el apartado 8, porque todavía hay NaN


# 4. Limpieza de datos (duplicados, nulos y anómalos)

# Partidos
partidos_limpio = partidos.copy()

partidos_limpio.info()
print(partidos_limpio.describe())
for col in ["ronda", "pais_partido", "prorroga", "arbitro_partido"]:
    print(partidos_limpio[col].value_counts(dropna=False))

partidos_limpio[["marcador_local", "marcador_visitante"]].hist(bins=8, figsize=(10, 4))
plt.show()

partidos_limpio["ronda"].value_counts().plot(kind="bar")
plt.title("Partidos por ronda")
plt.show()

# Duplicados: hay 110 filas y solo 104 partidos. Miramos también el índice para no
# borrar dos partidos diferentes que tengan lo demás igual
print("Índices repetidos:", partidos_limpio.index.duplicated().sum())
partidos_limpio = partidos_limpio.reset_index().drop_duplicates().set_index("index_partido")
print("Índices repetidos después:", partidos_limpio.index.duplicated().sum())
print("Número de partidos:", partidos_limpio.shape[0])

# Nulos
print(resumen(partidos_limpio))
# Los NaN de penalty_local y penalty_visitante son partidos sin penaltis, y el enunciado dice que tiene que ser 0.
# Falta el árbitro de un partido y no hay de dónde sacarlo, así que le ponemos Desconocido para no borrar el partido
partidos_limpio[["penalty_local", "penalty_visitante"]] = partidos_limpio[["penalty_local", "penalty_visitante"]].fillna(0)
partidos_limpio["arbitro_partido"] = partidos_limpio["arbitro_partido"].fillna("Desconocido")

# Anómalos
# Los penaltis salen como 20, 30, 40... Están multiplicados por 10 (lo comprobamos con los
# eventos de Penalty Shootout Goal), así que dividimos entre 10
print(partidos_limpio.loc[partidos_limpio["penalty_local"] > 0, ["penalty_local", "penalty_visitante"]])
partidos_limpio[["penalty_local", "penalty_visitante"]] = partidos_limpio[["penalty_local", "penalty_visitante"]] / 10
print("Marcadores negativos:", ((partidos_limpio["marcador_local"] < 0) | (partidos_limpio["marcador_visitante"] < 0)).sum())
print("Penaltis sin prórroga:", ((partidos_limpio["penalty_local"] > 0) & (partidos_limpio["prorroga"] == "NO")).sum())
# En pais_partido sale USA y usa
partidos_limpio["pais_partido"] = partidos_limpio["pais_partido"].str.upper()
print(partidos_limpio["seleccion_local"].nunique(), partidos_limpio["seleccion_visitante"].nunique())  # tienen que salir 48


# Jugadores
jugadores_limpio = jugadores.copy()

jugadores_limpio.info()
print(jugadores_limpio.describe())
print(jugadores_limpio["seleccion_nacional"].nunique())  # 48
print(jugadores_limpio["posicion"].value_counts())
# club_jugador tiene muchos valores, así que miramos solo el principio y el final
conteo_clubes = jugadores_limpio["club_jugador"].value_counts()
print(conteo_clubes.head(10))
print(conteo_clubes.tail(10))
print(jugadores_limpio[["goles", "asistencias", "tiros", "tarjetas_amarillas", "tarjetas_rojas",
                        "partidos_jugados", "minutos_jugados"]].agg(["min", "max"]))

fig, axes = plt.subplots(1, 2, figsize=(14, 5))
sns.histplot(jugadores_limpio["calificacion_media"], binwidth=0.25, ax=axes[0])
axes[0].set_title("calificacion_media")
sns.histplot(jugadores_limpio["valor_mercado"], binwidth=5, ax=axes[1])
axes[1].set_title("valor_mercado")
plt.show()
# En calificacion_media hay un grupo de ceros separados del resto (6-8),
# y valor_mercado está muy sesgado y tiene algún 0

# Duplicados
print("Filas duplicadas:", jugadores_limpio.reset_index().duplicated().sum())
print("Nombres repetidos:", jugadores_limpio.index.duplicated().sum())
print(jugadores_limpio[jugadores_limpio.index.duplicated(keep=False)].sort_index()[["seleccion_nacional", "posicion"]])
# Ali Ahmed son dos jugadores distintos (otra selección y otra posición), así que se quedan los dos.
# "Mc" son 7 jugadores con el nombre cortado en squads_players. En player_stats está entero,
# así que lo cogemos de ahí (estos apellidos no tienen tildes, así que no hay problema)
jugadores_limpio = jugadores_limpio.reset_index()
truncados = jugadores_limpio["nombre_jugador"] == "Mc"
jugadores_limpio.loc[truncados, "nombre_jugador"] = nombres_stats.loc[truncados, "player_name_stats"]
jugadores_limpio = jugadores_limpio.set_index("nombre_jugador")
print("Nombres repetidos después:", jugadores_limpio.index.duplicated().sum())  # queda 1, que es Ali Ahmed

# Nulos
print(resumen(jugadores_limpio))
# Los nulos de goles, asistencias, tiros y tarjetas son de los jugadores que no han jugado
# ningún partido. Si no han jugado, tiene que ser 0
sin_jugar = jugadores_limpio["partidos_jugados"] == 0
contadores = ["goles", "asistencias", "tiros", "tarjetas_amarillas", "tarjetas_rojas"]
print(sin_jugar.sum(), jugadores_limpio.loc[sin_jugar, contadores].isna().all().all())
jugadores_limpio.loc[sin_jugar, contadores] = 0
# paradas y goles_concedidos solo son de porteros; en los demás el NaN significa que no aplica y se deja.
# En tiros quedan 107 nulos de jugadores que sí jugaron. No se pueden sacar de ningún sitio, así que se dejan.
# valor_mercado y calificacion_media se imputan en el apartado 7

# Anómalos
# calificacion_media = 0 son jugadores de 1 o 2 minutos, pero otros con los mismos minutos tienen
# notas normales y la nota más baja de verdad es 3.7. Entonces el 0 es que no tiene nota y lo pasamos a NaN
ceros_nota = jugadores_limpio["calificacion_media"] == 0
print(jugadores_limpio.loc[ceros_nota, ["partidos_jugados", "minutos_jugados", "posicion"]])
print("Nota más baja:", jugadores_limpio.loc[~ceros_nota, "calificacion_media"].min())
jugadores_limpio["calificacion_media"] = jugadores_limpio["calificacion_media"].mask(ceros_nota)

# valor_mercado = 0: solo hay uno y el siguiente es 0.025, así que lo tomamos como que falta el dato
print(jugadores_limpio["valor_mercado"].nsmallest(4))
jugadores_limpio["valor_mercado"] = jugadores_limpio["valor_mercado"].mask(jugadores_limpio["valor_mercado"] == 0)

# No puede haber más goles que tiros; en esos casos ponemos tiros = goles
incoherentes = jugadores_limpio["goles"] > jugadores_limpio["tiros"]
print(jugadores_limpio.loc[incoherentes, ["goles", "tiros", "minutos_jugados"]])
jugadores_limpio["tiros"] = jugadores_limpio["tiros"].mask(incoherentes, jugadores_limpio["goles"])

# Comprobamos que nadie juega más de 120 minutos por partido y que no hay negativos
print((jugadores_limpio["minutos_jugados"] > jugadores_limpio["partidos_jugados"] * 120).sum())
print((jugadores_limpio.select_dtypes("number") < 0).sum().sum())


# Eventos
# Aquí solo quitamos nulos y miramos los duplicados; lo de los minutos va en el apartado 5
eventos_limpio = eventos.copy()

eventos_limpio.info()
print(eventos_limpio["minuto_evento"].describe())
print(eventos_limpio["tipo_evento"].value_counts(dropna=False))

plt.figure(figsize=(9, 5))
sns.histplot(eventos_limpio["minuto_evento"], binwidth=5)
plt.title("minuto_evento")
plt.show()
# Hay minutos negativos y otros muy grandes (301, 500, 999...)

# Hay filas que están enteras vacías. No son eventos, así que se borran
print(eventos_limpio[eventos_limpio["index_partido"].isna()])
eventos_limpio = eventos_limpio.dropna(how="all")

# Hay index_evento repetidos: algunos son iguales y otros tienen el minuto mal.
# Lo arreglamos en el apartado 5, después de quitar los minutos malos
print("index_evento repetidos:", eventos_limpio.index.duplicated().sum())
print(eventos_limpio[eventos_limpio.index.duplicated(keep=False)].sort_index())


# 5. Depuración de eventos (minutos anómalos y tipos de evento)

# Los minutos tienen que estar entre 1 y 121 (120 con la prórroga, y la tanda de penaltis
# se apunta en el 121). Lo que esté fuera lo ponemos como NaN
fuera_rango = ~eventos_limpio["minuto_evento"].between(1, 121) & eventos_limpio["minuto_evento"].notna()
print("Minutos fuera de rango:", fuera_rango.sum())
print(eventos_limpio[fuera_rango])
eventos_limpio["minuto_evento"] = eventos_limpio["minuto_evento"].mask(fuera_rango)

# Ordenamos por minuto para que los NaN se queden al final, y así con keep="first"
# nos quedamos con el evento que tiene el minuto bien
eventos_limpio = (eventos_limpio.reset_index()
                  .sort_values("minuto_evento")
                  .drop_duplicates(subset="index_evento", keep="first")
                  .set_index("index_evento")
                  .sort_index())
print("index_evento repetidos después:", eventos_limpio.index.duplicated().sum())

# Review VAR y VAR Review son lo mismo
eventos_limpio["tipo_evento"] = eventos_limpio["tipo_evento"].replace("Review VAR", "VAR Review")
print(eventos_limpio["tipo_evento"].value_counts())

# Miramos que los eventos cuadren con el partido
eventos_limpio = eventos_limpio.join(partidos_limpio["prorroga"], on="index_partido")
# No puede haber eventos de la tanda en partidos sin prórroga
tanda = eventos_limpio["tipo_evento"].str.startswith("Penalty Shootout")
print("Eventos de tanda sin prórroga:", (tanda & (eventos_limpio["prorroga"] == "NO")).sum())
# Si no hubo prórroga, un minuto mayor que 100 no tiene sentido aunque haya descuento, así que lo ponemos NaN
sin_prorroga_anomalo = (eventos_limpio["prorroga"] == "NO") & (eventos_limpio["minuto_evento"] > 100)
print(eventos_limpio[sin_prorroga_anomalo])
eventos_limpio["minuto_evento"] = eventos_limpio["minuto_evento"].mask(sin_prorroga_anomalo)
eventos_limpio = eventos_limpio.drop(columns="prorroga")

# Los que no tienen minuto no se borran porque se imputan luego
print("Eventos sin minuto:", eventos_limpio["minuto_evento"].isna().sum())


# 6. Fechas con expresiones regulares

# Las fechas vienen en un montón de formatos distintos. Con re.fullmatch vemos cuál es
# cada uno y lo pasamos a datetime
print(partidos_limpio["fecha_partido"].unique())

meses = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7,
    "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}


def homogeneizar_fecha(fecha):
    fecha = str(fecha).strip()

    # DD/MM/YYYY o MM/DD/YYYY
    # El Mundial es en junio y julio, así que el mes tiene que ser 6 o 7. Miramos primero el
    # segundo número porque no hay partidos el 7 de junio pero sí el 6 de julio
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", fecha):
        n1, n2, anio = map(int, fecha.split("/"))
        if n2 in [6, 7]:
            dia, mes = n1, n2
        elif n1 in [6, 7]:
            mes, dia = n1, n2
        else:
            return pd.NaT
        return datetime(anio, mes, dia)

    # 12 June 2026
    elif re.fullmatch(r"\d{1,2} [A-Za-z]+ \d{4}", fecha):
        dia, mes_txt, anio = fecha.split()
        return datetime(int(anio), meses[mes_txt.lower()], int(dia))

    # June 13, 2026
    elif re.fullmatch(r"[A-Za-z]+ \d{1,2}, \d{4}", fecha):
        mes_txt, dia, anio = fecha.replace(",", "").split()
        return datetime(int(anio), meses[mes_txt.lower()], int(dia))

    # 13-jun-26
    elif re.fullmatch(r"\d{1,2}-[A-Za-z]{3}-\d{2}", fecha):
        dia, mes_txt, anio = fecha.split("-")
        return datetime(2000 + int(anio), meses[mes_txt.lower()], int(dia))

    # 2026-06-13T19:00:00Z
    elif re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", fecha):
        return datetime.strptime(fecha, "%Y-%m-%dT%H:%M:%SZ")

    # 14.06.2026
    elif re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", fecha):
        return datetime.strptime(fecha, "%d.%m.%Y")

    # Jun 14 2026
    elif re.fullmatch(r"[A-Za-z]{3} \d{1,2} \d{4}", fecha):
        mes_txt, dia, anio = fecha.split()
        return datetime(int(anio), meses[mes_txt.lower()], int(dia))

    # 20260614
    elif re.fullmatch(r"\d{8}", fecha):
        return datetime.strptime(fecha, "%Y%m%d")

    # 06-15-2026 (formato americano)
    elif re.fullmatch(r"\d{2}-\d{2}-\d{4}", fecha):
        return datetime.strptime(fecha, "%m-%d-%Y")

    # 14 de junio de 2026
    elif re.fullmatch(r"\d{1,2} de [A-Za-záéíóúñ]+ de \d{4}", fecha):
        partes = fecha.split()
        return datetime(int(partes[4]), meses[partes[2].lower()], int(partes[0]))

    # Si no es ninguno de los anteriores
    return pd.NaT


# Con normalize quitamos la hora que tienen las fechas tipo 2026-06-13T19:00:00Z
partidos_limpio["fecha_partido"] = pd.to_datetime(partidos_limpio["fecha_partido"].apply(homogeneizar_fecha)).dt.normalize()
print("Fechas sin reconocer:", partidos_limpio["fecha_partido"].isna().sum())
print(partidos_limpio["fecha_partido"].agg(["min", "max"]))


# 7. Imputación de datos faltantes

# valor_mercado con la media de la selección
# Primero miramos que los nulos no estén todos en la misma selección
print(jugadores_limpio["valor_mercado"].isna().groupby(jugadores_limpio["seleccion_nacional"]).sum()
      .sort_values(ascending=False).head(10))

media_seleccion = jugadores_limpio.groupby("seleccion_nacional")["valor_mercado"].transform("mean")
jugadores_limpio["valor_mercado"] = jugadores_limpio["valor_mercado"].fillna(media_seleccion)
print("Nulos en valor_mercado:", jugadores_limpio["valor_mercado"].isna().sum())

# calificacion_media con regresión
# Solo imputamos a los que han jugado; si no han jugado ningún partido no tienen nota y se queda en NaN.
# Hacemos un modelo para porteros y otro para el resto porque la nota depende de cosas distintas
nulos_cm = jugadores_limpio[jugadores_limpio["calificacion_media"].isna()]
print(pd.crosstab((nulos_cm["partidos_jugados"] > 0).values, (nulos_cm["posicion"] == "GK").values,
                  rownames=["Ha jugado"], colnames=["Portero"]))

x_campo = ["goles", "asistencias", "tarjetas_amarillas", "tarjetas_rojas"]
x_portero = ["paradas", "goles_concedidos"]

es_gk = jugadores_limpio["posicion"] == "GK"
a_imputar = jugadores_limpio["calificacion_media"].isna() & (jugadores_limpio["partidos_jugados"] > 0)
train = jugadores_limpio.dropna(subset=["calificacion_media"])

modelo_campo = LinearRegression().fit(train.loc[train["posicion"] != "GK", x_campo],
                                      train.loc[train["posicion"] != "GK", "calificacion_media"])
modelo_gk = LinearRegression().fit(train.loc[train["posicion"] == "GK", x_portero],
                                   train.loc[train["posicion"] == "GK", "calificacion_media"])

mask_campo = a_imputar & ~es_gk
mask_gk = a_imputar & es_gk
jugadores_limpio.loc[mask_campo, "calificacion_media"] = modelo_campo.predict(jugadores_limpio.loc[mask_campo, x_campo])
jugadores_limpio.loc[mask_gk, "calificacion_media"] = modelo_gk.predict(jugadores_limpio.loc[mask_gk, x_portero])

# Que la nota quede entre 0 y 10
jugadores_limpio["calificacion_media"] = jugadores_limpio["calificacion_media"].clip(0, 10).round(2)
print("Imputados de campo y porteros:", mask_campo.sum(), mask_gk.sum())
print(jugadores_limpio.loc[a_imputar, "calificacion_media"].agg(["min", "max"]))

# minuto_evento con interpolación
# Los eventos de cada partido van en orden por index_evento, así que el minuto que falta lo
# sacamos interpolando con el evento de antes y el de después del mismo partido.
# A los de la tanda les ponemos 121 directamente, porque la tanda siempre va en el 121
eventos_limpio = eventos_limpio.sort_values(["index_partido", "index_evento"])
eventos_limpio["imputado"] = eventos_limpio["minuto_evento"].isna()

tanda = eventos_limpio["tipo_evento"].str.startswith("Penalty Shootout")
eventos_limpio.loc[tanda & eventos_limpio["minuto_evento"].isna(), "minuto_evento"] = 121

eventos_limpio["minuto_evento"] = (
    eventos_limpio.groupby("index_partido")["minuto_evento"]
    .transform(lambda m: m.interpolate("linear", limit_direction="both"))
    .round()
)
print("Nulos en minuto_evento:", eventos_limpio["minuto_evento"].isna().sum())
print(eventos_limpio[eventos_limpio["imputado"]].head(10))
eventos_limpio = eventos_limpio.drop(columns="imputado").sort_index()


# 8. Tipos y exportación a Excel

# Ahora que no quedan NaN por imputar ponemos los tipos. Int64 es para los enteros que pueden tener NaN
partidos_final = partidos_limpio.astype({
    "marcador_local": int, "marcador_visitante": int,
    "penalty_local": int, "penalty_visitante": int,
})

eventos_final = eventos_limpio.astype({"minuto_evento": int, "index_partido": int})

jugadores_final = jugadores_limpio.astype({
    "partidos_seleccion": int, "partidos_jugados": int, "minutos_jugados": int,
    "goles": int, "asistencias": int, "tarjetas_amarillas": int, "tarjetas_rojas": int,
    "tiros": "Int64", "paradas": "Int64", "goles_concedidos": "Int64",
    "valor_mercado": float, "calificacion_media": float,
})
jugadores_final["valor_mercado"] = jugadores_final["valor_mercado"].round(2)

print(partidos_final.shape)
print(partidos_final.dtypes)
print(eventos_final.shape)
print(eventos_final.dtypes)
print(jugadores_final.shape)
print(jugadores_final.dtypes)

# La fecha se guarda como fecha y en el Excel sale como dd/mmm/aa
with pd.ExcelWriter("partidosWC26.xlsx", datetime_format="dd/mmm/yy", date_format="dd/mmm/yy") as writer:
    partidos_final.to_excel(writer)
eventos_final.to_excel("eventosWC26.xlsx")
jugadores_final.to_excel("jugadoresWC2026.xlsx")

print("Excels guardados")
