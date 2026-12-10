# Proyecto colaborativo - Mundial 2026

Adquisición y Visualización de Datos (2026-27). Grupo 19: Arturo Sanz Muñoz-Cariñanos y Javier Milagro Caro.

Repositorio: https://github.com/JaviMilagro/proyecto-colaborativo-adquisicion

## Contenido

| Archivo | Bloque | Qué es |
|---|---|---|
| `Bloque_1.py` | 1 | Limpieza y tratamiento de los CSV de `datasetsWC26/`. Genera los tres Excel de resultados |
| `Bloque_2.py` | 2 | Aplicación de Streamlit con los tres análisis (ventanas de partidos, rendimiento de jugadores e impacto arbitral) |
| `Bloque3.pbix` | 3 | Informe de Power BI (lleva los datos dentro) |
| `Bloque_4.py` | 4 | Aplicación de Streamlit con las consultas a las APIs de football-data.org y OpenStreetMap |
| `datasetsWC26/` | 1 | CSV originales |
| `partidosWC26.xlsx`, `eventosWC26.xlsx`, `jugadoresWC2026.xlsx` | 1 | Excel de resultados del Bloque 1. Los usa el Bloque 2, y el Bloque 4 usa `partidosWC26.xlsx` |
| `jugadoresWC26.xlsx` | 4 | Excel de jugadores con el que se hizo y se entregó el Bloque 4 |
| `cache_fd/`, `cache_osm/` | 4 | Respuestas guardadas de las dos APIs |
| `estadiosWC26.xlsx` | 4 | Estadios con su latitud y longitud (ejercicio 6) |
| `requirements.txt` | - | Librerías necesarias para todos los bloques |

## Instalación

Hace falta Python 3. Desde la carpeta del repositorio:

```
python -m pip install -r requirements.txt
```

## Cómo ejecutar cada bloque

Todos los scripts se lanzan desde la carpeta del repositorio. Los bloques 2 y 4 no necesitan ejecutar antes el Bloque 1, porque sus Excel ya están subidos.

### Bloque 1

```
python Bloque_1.py
```

Lee los CSV de `datasetsWC26/` y al terminar guarda `partidosWC26.xlsx`, `eventosWC26.xlsx` y `jugadoresWC2026.xlsx`. Genera los mismos datos que ya hay en el repositorio, así que se puede ejecutar sin miedo a romper los otros bloques. Cada vez que sale un gráfico el script se para hasta que se cierra la ventana.

### Bloque 2

```
python -m streamlit run Bloque_2.py
```

Se abre en el navegador. Usa los tres Excel de resultados del Bloque 1.

### Bloque 3

Abrir `Bloque3.pbix` con Power BI Desktop.

### Bloque 4

```
python -m streamlit run Bloque_4.py
```

Tiene tres pestañas: fecha de nacimiento de los jugadores (ejercicio 3), jugadores de las cinco grandes ligas (ejercicio 4) y mapa de los estadios (ejercicios 6 y 7). La documentación de las dos APIs (ejercicios 2 y 5) está en los comentarios del principio del script.

Como las respuestas de las APIs están guardadas en `cache_fd` y `cache_osm`, no hace ninguna llamada ni pide token. Hace falta internet para que Plotly dibuje el fondo del mapa.

Para repetir la descarga desde cero:

1. Registrarse en https://www.football-data.org/ (el token llega por correo).
2. Borrar las carpetas `cache_fd` y `cache_osm` y lanzar la aplicación.
3. Escribir el token en la terminal desde la que se lanzó Streamlit cuando aparezca `Escribe tu token:`. Tarda algo más de un minuto porque respeta los límites de las dos APIs. El token no se guarda en ningún archivo.

## Resultados principales del Bloque 4

- El 55,2 % de los jugadores del Mundial nació de enero a junio (lo esperado es el 49,6 %). La diferencia es significativa (chi-cuadrado, p = 0,0035), pero no aumenta con la ronda alcanzada (p = 0,31).
- 485 de los 1.248 jugadores (38,9 %) juegan en una de las cinco grandes ligas, frente al 52,3 % de 2018 y el 50,2 % de 2022. La bajada se explica por las 16 selecciones que entran con la ampliación.
- Los 16 estadios tienen coordenadas comprobadas. MetLife y Hard Rock son los que más partidos acogieron (9).
