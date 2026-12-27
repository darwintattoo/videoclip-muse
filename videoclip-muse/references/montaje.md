# Cómo se hizo el videoclip de Pico

## Materiales y reloj

En el proyecto original la carpeta de trabajo se llama `Montaje-Muse`. La frontal aprobada está en `Prueba-Muse.mp4`. Las tomas sin retoque están en `tomas/01-Muse.mp4` a `tomas/06-Muse.mp4`. Los retratos están en `retratos`. El WAV está en la carpeta hermana `Audio-del-reel`. La skill contiene código y parámetros. Los archivos privados siguen en el proyecto.

La música autorizada procedía de un MP4 aportado por el usuario. Se extrajo de 1,43 a 15,08 s para evitar el ruido y el reinicio. Eran 601 965 muestras por canal a 44 100 Hz, estéreo PCM16, 13,65 s. El primer ataque ya venía recortado. Solo para ese archivo, el equivalente de extracción es `ffmpeg -n -i entrada.mp4 -map 0:a:0 -vn -af atrim=start=1.43:end=15.08,asetpts=PTS-STARTPTS -c:a pcm_s16le maestro.wav`. En otro trabajo usa los tiempos de ese material.

Se generaron seis videos de 14 s a 720 × 1280 y 24 fps. Cada uno utilizó su propia imagen y el mismo WAV. La primera imagen se basó en la hoja del personaje. Las imágenes 2 a 6 se editaron a partir de la primera. Los cargos históricos de video no presuponen el precio ni la autorización de otro trabajo.

La segunda frase empezaba 302 400 muestras después de la primera, unos 6,857 s. La entrada de la pared se situó en el fotograma 164. Cada plano usa el mismo contador global. Solo las animaciones de entrada llevan un contador local. El final de imagen se redondea hacia arriba a 328 cuadros, 13,667 s, y la música conserva sus 13,65 s.

## Peticiones para un nuevo trabajo

Lee los seis pares exactos en [prompts-pico.json](prompts-pico.json). Sustituye el personaje, la identidad visual, el fondo, los accesorios y las marcas de tiempo con datos comprobados. Mantén los tiempos del audio original. Para un sujeto humano elimina del prompt los elementos de pantalla, dientes dibujados y carcasa. No lleves el ajuste de la boca de Pico a otro rostro. La descripción de la referencia debe coincidir con los píxeles de la imagen final.

Plantilla de instrucciones de video en inglés para una nueva vista. Sustituye los campos antes de enviar.

```text
Open directly on [name] from @Image1. Keep the exact identity, [key facial features], [accessories], natural texture, [view angle] and plain [color] background. The full floating head remains inside the frame with room around the silhouette. One continuous locked-off vertical portrait at a constant scale. Keep the lips clearly visible.
[name] performs the lead vocal in @Audio1 from the very first audible syllable. Follow the recording syllable by syllable, with clear lip closures, open vowels and natural pauses. [Describe only timing cues actually present in this recording.] Hold the final vowel until the voice ends, then settle naturally.
Copy the audio from @Audio1 exactly without any changes.
```

Para un nuevo WAV, escucha también la voz aislada perceptualmente dentro de la mezcla. Combina máximos de graves, ataques agudos y límites de frase para decidir los cortes. Guarda los tiempos como cuadros desde cero. El programa de montaje lee esa lista. La detección de golpes y la valoración de labios se hacen antes de aprobarla. Ajusta la duración de cada efecto a la frase y a la legibilidad de los rasgos.

## Ejecución local

Se probó con Python 3.12, NumPy, OpenCV, Pillow, FFmpeg con libx264 y FFprobe. Se requiere Python 3.11 o superior por `hashlib.file_digest`. Usa los ejecutables presentes y comprueba los imports. Para preparar el entorno con Python, usa `python -m pip install numpy opencv-python Pillow`. Para los comandos de abajo sustituye python por el ejecutable real si hace falta. Si FFmpeg o FFprobe están fuera del PATH, usa `--ffmpeg` y `--ffprobe` con rutas absolutas en los comandos que los necesitan. Las fuentes originales son Consolas Bold y Arial Bold. Se admiten rutas TTF con MUSE_MONO y MUSE_SANS. En su ausencia se prueban fuentes DejaVu si faltan las de Windows.

Ejemplo desde la raíz de la skill. La variable `$base` de PowerShell debe señalar a la carpeta Montaje-Muse. Elige nombres de salida nuevos.

```powershell
python -B scripts/montar.py references/pico.json --base "$base" --salida "$base/contacto-nuevo.jpg"
python -B scripts/montar.py references/pico.json --base "$base" --salida "$base/montaje-nuevo.mp4"
python -B scripts/verificar.py "$base/montaje-nuevo.mp4" "$base/../Audio-del-reel/Cancion-del-reel.wav"
```

El JPG toma el centro de cada tramo. Sirve para inspeccionar encuadres. Verifica aparte los barridos y el resultado en movimiento. La salida MP4 usa H.264, 24 fps y AAC con la pista del WAV. El comando de verificación decodifica el archivo completo, comprueba dimensiones, número de cuadros y formato de audio, y busca desfase por correlación en cinco ventanas. Un valor nulo indica señal insuficiente. Las cifras de 2 ms y 0,95 son alertas técnicas de la comparación del máster, no criterios de evaluación de labios. Examina también el inicio, todos los cortes críticos y el final en video y audio.

## Adaptación de la plantilla

Copia [pico.json](pico.json) al directorio de trabajo. Conserva el original. Las rutas relativas se interpretan desde el plan o desde `--base`.

- `identificador` contiene el texto corto que se imprime con el número de vista en el HUD y en el fondo tipográfico. Sustituye PICO cuando cambie el sujeto.
- `audio` es el WAV maestro completo del montaje. `tomas` son seis archivos, en orden frontal, gafas, contrapicado, perfil, auriculares y esquí o sus equivalentes creativos. La plantilla presupone 720 × 1280, 24 fps constantes, cabeza centrada cerca de (360, 590), sin adelantar ni retrasar el audio. Normaliza las entradas antes de montar. Si se usaron ventanas cortas, primero recompón la línea temporal de cada fuente y verifica cobertura donde se ve.
- `sha256` identifica el WAV y después cada toma en su orden. Al cambiar el material registra las huellas nuevas en la copia del plan. Los hashes de referencia protegen el caso original. La plantilla pública deja fuera los hashes del material de ejemplo. Registra los tuyos en tu copia del plan antes de montar.
- `cortes` contiene pares de fotograma inicial y nombre del efecto, ordenados desde cero. Cada intervalo termina al comenzar el siguiente. `barridos` usa el número de fotograma del corte como clave y h o v como dirección.
- `perfil` admite `pico` con detección amarilla para las tomas originales y `externo` para sujetos distintos. El último consume máscaras y regiones ya calculadas. No detecta rostros automáticamente.

Para un sujeto diferente separa la cabeza del fondo conservando pelo y accesorios, rastrea los ojos y la boca en cada cuadro y revisa los perfiles, giros y oclusiones. Guarda una máscara de video por vista con la misma geometría, cadencia e inicio, negro para el fondo y blanco para la cabeza. FFV1 en AVI funciona sin compresión con pérdidas. Usa rectángulos en píxeles [x, y, ancho, alto] que contengan ambos ojos y la boca por separado. La boca debe caber incluso en la apertura máxima. En la copia del plan añade `seguimiento`, un arreglo de seis objetos en el orden de las tomas. Ejemplo de un objeto y de un fotograma del archivo de regiones, respectivamente.

```json
{"mascara":"mascaras/01.avi","regiones":"regiones/01.json"}
```

```json
{"ojos":[215,584,290,84],"boca":[230,700,260,118]}
```

Cada archivo de regiones contiene un arreglo de estos registros desde el fotograma cero. Comprobar que las ventanas no se pisan. El modo externo se probó con datos de Pico y cortes diferentes. Falta validar detección, continuidad y calidad en rostros humanos.

## Orden visual de la pieza

| Efecto | Resultado |
|---|---|
| entrada | Acercamiento inicial a la sonrisa que se abre a frontal con ondas de contorno. |
| hud | Esquinas, puntos y línea de seguimiento sobre la segunda vista. |
| barrido y ascii | Relieve de caracteres con revelado de la tercera vista y repetición posterior sobre la segunda. |
| tipo | Tipografía en direcciones alternas detrás del perfil. |
| mascara | Silueta negra con ventanas independientes de ojos y boca sobre naranja. |
| trama y tintas | Semitono azul sobre la quinta vista y después la tercera. Duotono turquesa sobre la sexta. |
| detalle | Dos ampliaciones que siguen los ojos y la boca de la quinta vista. |
| duo y pared | Dos ángulos enfrentados y alejamiento hasta 25 casillas sincronizadas. |
| trio | Entrada escalonada de los fondos laterales alrededor del frontal. |
| espejo | Dos caras enfrentadas a partir del perfil. |
| rafaga y cierre | Seis cambios de tres cuadros, separación RGB, destello y retorno al frontal. |

## Retoque exclusivo del original

La frontal de Muse entraba con la boca cerrada y volvía a la sonrisa demasiado pronto. Se transfirieron gestos del mismo clip en los cuadros 0–2 y 311–323 con seguimiento de la pantalla. El archivo aprobado ya lleva la corrección. Para reconstruirlo desde el original exacto se puede ejecutar `python -B scripts/ajuste_pico.py --base "$base" --salida "$base/frontal-reconstruida.mp4"`. El script comprueba las huellas de la toma y el WAV antes de actuar. Revisa la hoja JPG que genera. No parchees otro archivo con esos índices.

Guarda en tu carpeta de trabajo las huellas SHA-256 de la frontal aprobada y del MP4 final. Diferentes fuentes, códecs y versiones pueden cambiar los bytes. Comprueba también la imagen y el audio.
