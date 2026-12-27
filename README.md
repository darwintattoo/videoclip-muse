# Videoclip Muse

Por **Darwin** ([@darwintattoo](https://github.com/darwintattoo))

Una skill de Codex para montar un videoclip vertical con seis versiones del mismo personaje cantando una canción. Cada toma empieza en el mismo punto del audio. Si el montaje cambia de vista en el segundo ocho, entra el segundo ocho de la nueva toma. Así se mantiene la voz continua incluso en el mosaico de 25 caras.

## Primer uso

Descarga el ZIP del repositorio, descomprímelo y copia la carpeta [`videoclip-muse`](videoclip-muse) dentro de `$HOME/.agents/skills/`. Comprueba que el archivo quedó en `$HOME/.agents/skills/videoclip-muse/SKILL.md`. Si la skill aún no aparece, reinicia Codex. Puedes consultar la [guía de instalación de skills](https://developers.openai.com/codex/skills/).

Adjunta un retrato frontal y una canción que puedas usar. Prueba con este pedido en Codex.

> Usa $videoclip-muse con esta foto y esta canción. Conserva el audio y los tiempos. Enséñame primero la toma frontal y el coste estimado de las demás.

Cuando ya tengas las seis tomas puedes pedir otra edición.

> Usa $videoclip-muse con estas seis tomas y el WAV original. Haz que el mosaico entre en el primer golpe del estribillo. Reutiliza los videos sin volver a generarlos.

## Qué necesitas

- **Para generar tomas** usa una herramienta de imágenes, acceso propio a Muse Video 2 y la skill complementaria `meta-muse-video-2` con la [guía de Meta](https://dev.meta.ai/docs/skills/muse-video-2-guide.md). El ejemplo usa `meta/muse-video-2/reference-to-video` en fal. Generar tomas puede tener coste. Los scripts de este repositorio solo trabajan con archivos locales.
- **Para editar tomas existentes** usa Python 3.11 o posterior, FFmpeg con libx264, FFprobe y las bibliotecas de Python que se instalan con `python -m pip install numpy opencv-python Pillow`. La plantilla recibe seis tomas verticales de 720 × 1280 a 24 fps y un WAV maestro. Exporta un MP4 de 1080 × 1920 a 24 fps con audio AAC.

## Adapta los efectos a tu material

El [plan de Pico](videoclip-muse/references/pico.json) organiza 17 tramos con barridos, tipografía, semitono, espejo, acercamientos a ojos y boca y un mosaico. Copia el plan a tu carpeta de trabajo y ajusta los cortes al ritmo de tu canción. Puedes consultar los [seis pares de prompts](videoclip-muse/references/prompts-pico.json) y la [guía de montaje con comandos y formatos](videoclip-muse/references/montaje.md).

El perfil `pico` localiza la pantalla amarilla del personaje de ejemplo. **Para un rostro humano usa el perfil `externo`** y prepara una máscara y las regiones de ojos y boca por fotograma para cada vista. El montaje lee ese seguimiento. La detección facial automática queda fuera del paquete.

La [verificación](videoclip-muse/scripts/verificar.py) mide el desfase de la pista en cinco puntos. Para evaluar los labios, reproduce el video con sonido y revisa las sílabas rápidas, las pausas y el cierre.

Guarda tus fotos, música, tomas y credenciales fuera del repositorio. El ejemplo incluye instrucciones, código y parámetros. Los medios y el acceso a servicios los aporta cada usuario.
