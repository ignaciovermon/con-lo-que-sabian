# ¿Y si...? Chile

Genera, publica y continúa videos verticales de dibujos animados sobre la historia de Chile, y sobre futuros posibles, según lo que vota la audiencia. Todo usa software libre y cuotas gratuitas.

## Qué hace cada día (hora de Chile)

| Tarea | Cuándo | Qué hace |
|---|---|---|
| Preparar | por la mañana, desde las 8:00 | Lee tus respuestas de Telegram, toma los guiones que Claude dejó escritos en `datos/episodios/` hasta tener 3 en reserva, dibuja una hoja con todas las escenas y te los manda a revisar |
| Publicar | 3 videos al día: desde las 12:00, las 16:00 y las 20:00 (un intento atrasado vale hasta las 3:00) | Si ya cerró una votación (15 horas), cuenta los votos, elige la rama y publica la parte 2. Si no, publica la parte 1 de otra historia aprobada |
| Reporte | Una vez al día, desde las 9:00, con el primer intento de Publicar | Te manda los seguidores de cada red y las vistas, likes y compartidos de cada video de los últimos 30 días. Para pedirlo ya: tarea **Reporte diario** en Actions |
| Semanal | Domingo 11:17 | Te manda tiempo medio visto, porcentaje visto y seguidores por video, con la mediana de la semana |
| Compilar | A mano, con 4 sagas terminadas o más | Une hasta 8 sagas en un video horizontal con capítulos y lo sube a YouTube en privado, para que lo revises |

Para ver un video sin publicarlo, lanza **Video de muestra** en Actions: queda en Releases, «Muestras».

Las tareas programadas solo corren si existe la variable `ACTIVO` con valor `si` (Settings, Secrets and variables, Actions, Variables). Bórrala para pausar todo.

Un guion se aprueba solo si su ficha tiene 2 o más fuentes de sitios distintos y pasa todas las revisiones. Si no, espera a que pulses **Aprobar** en Telegram. Con `"aprobacion": "manual"` en `config.json`, todos esperan.

## Órdenes de Telegram

El bot lee los mensajes cuando corre una tarea, no al instante. Telegram los guarda 24 horas.

- Botones **Aprobar** y **Descartar** de cada guion. Se puede descartar uno aprobado mientras no se haya publicado.
- Responder al mensaje del guion con texto: anota el cambio y frena ese guion hasta que Claude lo corrija. Sirve también para los dibujos: «en la escena 7 muestra el mapa».
- `/tiktok 12 8`: suma 12 votos A y 8 votos B vistos en TikTok.
- `/temas`: historias verificadas que quedan e ideas guardadas.
- `/tema Rancagua`: esa historia pasa a ser la siguiente. Si no está escrita, el guion llega por la mañana.
- `/idea` y un texto: guarda un tema nuevo. No se produce hasta investigarlo con 2 fuentes y crear su ficha.
- `/estado`: muestra los episodios.

## Carpetas

```
clqs/            código (flujo.py une todo; cada archivo hace una sola cosa)
prompts/         prompt maestro
datos/           base de datos en JSON
fuentes/         Lilita One (licencia OFL)
musica/          pistas libres opcionales; vacía, se usa un fondo generado
tests/           pruebas automáticas
.github/workflows/  tareas programadas
```

## Usarlo en un computador

Necesita Python 3.13 y FFmpeg. En Linux, también `libegl1` y `libgl1`.

```bash
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
python -m clqs dibujos yelcho-1916      # hoja con todas las escenas
python -m clqs render yelcho-1916 parte_1
python -m clqs render yelcho-1916 parte_2_alternativa 16 9
python -m clqs comprobar      # prueba las claves sin publicar
```

Para salir de GitHub Actions, define los mismos secretos como variables de entorno y programa `python -m clqs preparar`, `publicar` y `semanal` con cron o el Programador de tareas.

## Base de datos

Son archivos JSON en `datos/`; cada cambio queda en el historial de Git.

**`sucesos.json`**, una ficha verificada por suceso: `id`, `titulo`, `anio`, `sello`, `opcion_a`, `opcion_b`, `opcion_real`, `hechos[{id, texto, fuentes}]`, `disputas`, `fuentes[{id, nombre, url}]`, `dibujo`, `estado`. Solo se usan las que dicen `pendiente_revision_humana`; las que dicen `en_pausa` o `falta_segunda_fuente` se saltan. Con `"tipo": "futuro"`, las dos opciones se tratan como escenarios y se rotulan así en pantalla.

El campo `dibujo` fija lo que puede aparecer en pantalla, para que nada quede fuera de época: `titulo`, `elenco` (cada personaje con su traje), `lugares`, `objetos`, `puntos` del mapa, `barco` y `portada`. Los nombres válidos están en `clqs/personajes.py`, `clqs/objetos.py` y `clqs/escenarios.py`.

**`episodios/<id>.json`**, el guion: `parte_1`, `parte_2_real`, `parte_2_alternativa`, `seo_y_copy`. Cada escena cita los hechos que usa y describe su dibujo.

**`estado.json`**:

```json
{
  "telegram_offset": 0,
  "episodios": {
    "yelcho-1916": {
      "estado": "parte_1_publicada",
      "version": 1,
      "creado": "2027-01-02T13:20:00+00:00",
      "tiktok": {"A": 12, "B": 8},
      "piezas": [{
        "parte": "parte_1",
        "fecha": "2027-01-03T22:25:00+00:00",
        "ids": {"youtube": "…", "instagram": "…"},
        "telegram": true,
        "duracion": 37.0
      }]
    }
  }
}
```

`estado` pasa por `en_revision`, `aprobado`, `parte_1_publicada` y `terminado`, o queda en `descartado`. En `ids`, `en_curso` significa subida empezada y `dudoso` que la red no confirmó.

**`metricas.json`**, un resumen por semana. **`reporte.json`**, los totales de cada red por día.

## Qué pasa cuando algo falla

| Fallo | Qué hace el sistema | Qué haces tú |
|---|---|---|
| Cuota de YouTube agotada | Reintenta con esperas crecientes y respeta la que pide el servicio | Nada; lo intenta mañana y te avisa |
| Un guion tiene una cifra sin fuente o mal formato | Las pruebas lo rechazan antes de llegar a Telegram | Leer los hechos antes de aprobar: el validador comprueba que cada escena cite la ficha, no que la interprete bien |
| Subtítulo desfasado | Cada frase se sincroniza por separado, así que un error no se arrastra. Si no reconoce la voz, estima los tiempos | Nada |
| Video con imagen y audio de distinta duración | No se publica y te avisa | Lanzar **Publicar** otra vez |
| Una red rechaza el video | Publica en las demás y te avisa | Corregir la clave y lanzar **Publicar** el mismo día |
| Una red no confirma, o la máquina se corta a mitad de subida | Lo marca `dudoso` y no lo repite, para no duplicarlo | Mirar la red y subirlo a mano si falta |
| No se pueden leer comentarios en ninguna red | No publica la parte 2: no inventa el resultado | Corregir la clave y lanzar **Publicar** |
| Menos de 10 votos | Gana igual la opción más votada, sin decir el porcentaje | Nada |
| Empate, o ningún voto | Cuenta lo que pasó de verdad | Nada |
| Instagram, TikTok o Facebook falla | Lo reintenta en las dos publicaciones siguientes; si no sale, te manda el archivo por Telegram | Nada, salvo que llegue el archivo. Para reintentar ya: tarea «Sincronizar redes» |
| Falta `BUFFER_API_KEY` | Te manda el archivo por Telegram | Subirlo a mano |
| No hay guion aprobado | No publica y te lo recuerda | Aprobar uno |

Los registros quedan 3 días en cada ejecución de la pestaña **Actions** (archivo `registro.log`), sin claves.

## Licencias

Los dibujos se generan con el código de este repositorio. El mapa usa costas de Natural Earth (dominio público) y las letras son Lilita One (OFL). Las pistas que pongas en `musica/` deben permitir uso comercial.
