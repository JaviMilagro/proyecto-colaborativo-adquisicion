# Bloque 4 - APIs de fútbol y de mapas

Grupo 19: Arturo Sanz Muñoz-Cariñanos y Javier Milagro Caro.

Repositorio del proyecto: PEGAR AQUÍ EL ENLACE

## Qué hace

`bloque_4.py` es una aplicación de Streamlit con tres pestañas:

1. **Ejercicio 3. Fecha de nacimiento.** Distribución del mes y del trimestre de nacimiento de los jugadores del Mundial 2026 y su relación con lo lejos que llegó cada selección.
2. **Ejercicio 4. Grandes ligas.** Jugadores de las cinco grandes ligas que estuvieron en el Mundial, reparto por selección y comparación con 2018 y 2022.
3. **Ejercicios 6 y 7. Estadios.** Coordenadas de los 16 estadios y mapa de burbujas con selector de ronda.

La documentación de las dos APIs (ejercicios 2 y 5) está en los comentarios del principio del script.

## Cómo ejecutarlo

```
python -m pip install -r requirements.txt
python -m streamlit run bloque_4.py
```

Hay que lanzarlo desde esta carpeta. No hace falta token ni conexión a las APIs: las respuestas ya están guardadas en `cache_fd` (football-data.org) y `cache_osm` (OpenStreetMap). Sí hace falta internet para que Plotly dibuje el fondo del mapa.

## Archivos

| Archivo | Contenido |
|---|---|
| `bloque_4.py` | Script con las consultas a las APIs, el tratamiento de los datos y los gráficos |
| `partidosWC26.xlsx`, `jugadoresWC26.xlsx` | Datos del Bloque 1 que usa el script |
| `cache_fd/` | Respuestas de football-data.org: plantillas del Mundial 2026 y de las cinco ligas en 2025-26 (6 llamadas) |
| `cache_osm/` | Respuestas de OpenStreetMap (Nominatim): una por estadio (16 llamadas) |
| `estadiosWC26.xlsx` | Resultado del ejercicio 6: estadios con su latitud y longitud |
| `requirements.txt` | Librerías necesarias |

## Repetir la descarga desde cero

1. Registrarse en https://www.football-data.org/ (el token llega por correo).
2. Crear en esta carpeta un archivo `.env` con la línea `FOOTBALL_DATA_TOKEN=tu_token`. Está en el `.gitignore` para que no se suba al repositorio.
3. Borrar las carpetas `cache_fd` y `cache_osm` y lanzar la aplicación. La primera vez tarda algo más de un minuto porque respeta los límites de las dos APIs.

## Resultados principales

- El 55,2 % de los jugadores del Mundial nació de enero a junio (lo esperado es el 49,6 %). La diferencia es significativa (chi-cuadrado, p = 0,0035), pero no aumenta con la ronda alcanzada (p = 0,31).
- 485 de los 1.248 jugadores (38,9 %) juegan en una de las cinco grandes ligas, frente al 52,3 % de 2018 y el 50,2 % de 2022. La bajada se explica por las 16 selecciones nuevas.
- Los 16 estadios tienen coordenadas comprobadas. MetLife y Hard Rock son los que más partidos acogieron (9).
