---
name: videoclip-muse
description: "Crea o reedita videoclips de retratos cantando con Muse Video 2 y una canción aportada, al estilo de Pico y las seis cabezas flotantes. Úsala también para repetir ese montaje con tomas existentes, efectos de ojos y boca, tipografía, espejo, trío y mosaico al ritmo. Para una consulta genérica de Muse o un video de letras sin retratos, usa la guía específica que corresponda."
---

# Videoclip Muse

El resultado es una interpretación continua que cambia de vista sin perder la voz. En la versión de Pico, seis tomas completas comparten el mismo inicio de canción. El montaje elige qué cara se ve en cada instante. El usuario puede pedir solo el piloto, un remontaje o la pieza completa. Respeta ese alcance.

## Recuperar el trabajo

Lee las [instrucciones de montaje](references/montaje.md), el [plan probado](references/pico.json) y los [prompts originales](references/prompts-pico.json). Los dos JSON son evidencia de un proyecto concreto. Para repetirlo con los materiales de ejemplo, localiza la carpeta `Montaje-Muse` junto a `Audio-del-reel` dentro de tu directorio de trabajo. Para otro trabajo crea una carpeta y un plan propios. Conserva intactos los originales.

Si ya existen tomas válidas, reutilízalas. En un remontaje salta las generaciones y trabaja directamente con el reloj común. La skill no realiza envíos de pago por sí sola ni concede permiso para modificar aplicaciones, publicar o gastar.

## Preparar las entradas

1. Recupera las fotos, el archivo de canción o el video que aportó el usuario y sus decisiones de tramo y estilo. Conserva el audio autorizado. Si solo hay un enlace de referencia y falta el archivo musical, busca primero en la biblioteca autorizada y pide el archivo si hace falta. No sustituyas la canción ni inventes otro texto.
2. Si procede, extrae el tramo una sola vez a WAV PCM estéreo, conservando velocidad, canales originales y tasa de muestreo. Registra inicio, fin, duración de muestras y hash. Escucha el inicio, pausas, entradas del canto, repeticiones y última sílaba. Marca golpes y tiempos de corte en el reloj de la canción. Distingue un fragmento elegido de una canción que se pidió entera.
3. Prepara el frontal desde el material aportado. Para el estilo de seis vistas, emplea el mismo frontal como referencia de identidad de las demás. Varía ángulo, fondo liso y accesorios, mantén escala, luz, altura de ojos y silueta entera. Comprueba que se ve la boca y que ningún accesorio la tapa. Las variantes del ejemplo son frontal, gafas, contrapicado, perfil, auriculares y gafas de esquí. Adapta su aspecto al sujeto real.

## Probar antes del lote

- Si se va a generar con Muse Video 2, aplica la versión instalada de `meta-muse-video-2` y su guía completa. Para imágenes usa la herramienta de imágenes disponible. Conserva el modelo elegido y los límites autorizados para el trabajo actual. Las cifras y permisos de Pico no se transfieren.
- En fal se usó `meta/muse-video-2/reference-to-video`. Una imagen de apertura por toma, el mismo WAV y el mismo origen temporal. Copia los patrones de referencias del ejemplo. Los prompts e indicaciones van en inglés. Si hay diálogo o locución española aprobada, mantenla literal entre comillas. En el caso musical basta la grabación. No reconstruyas la letra.
- Antes de cada envío con coste, coteja el texto final real, el modo, el orden y la identidad de referencias, encuadre, duración, audio, precio, gasto acumulado y permisos. Anota la evidencia. Repite si cambia algo. Comprueba la tarifa del momento. Un cargo histórico no es una cotización. Si la petición puede haber llegado al proveedor, comprueba el historial y el identificador antes de considerar otro envío.
- Para un trabajo nuevo genera **solo la frontal primero**. Revisa imagen y sonido completos, identidad, encuadre, boca en sílabas rápidas, pausas, primera vocal y último acento. Inspecciona los momentos dudosos cuadro por cuadro. Muestra la prueba al usuario. Si hay un fallo, corrige y comprueba antes de pasar al lote. Respeta el visto bueno cuando corresponda. Ningún reintento de pago sin autorización que lo cubra.
- Genera las otras cinco solo con el piloto validado y el lote autorizado. Un encargo de una sola prueba termina en esa prueba. Guarda cada original, prompt realmente enviado, parámetros, resultado y coste. Si la duración supera la admitida por la API, planifica bloques contiguos por frases, conserva el origen global y recompón cada vista completa antes de montar.

## Componer y entregar

Alinea cada interpretación a la misma pista. En el segundo ocho se usa la imagen del segundo ocho de cada vista. La ventana visible de una toma puede ser corta aunque la toma sea larga. Usa el [motor local](scripts/montar.py) y los [efectos](scripts/efectos.py) según la guía. Con otros rostros prepara nuevas máscaras y regiones. El detector amarillo y el [parche de la frontal](scripts/ajuste_pico.py) son específicos de Pico.

Vuelve a colocar una sola vez el WAV maestro al exportar. Ejecuta el [control técnico](scripts/verificar.py) y revisa el video completo con audio, con especial atención a los cambios de vista y al cierre. La correlación mide desfase de la pista. La sincronización labial exige revisión visible y audible. Comunica limitaciones reales.

Entrega el MP4 reproducible en el chat, enlace directo, duración, resolución final, coste comprobado si lo hubo y retoques relevantes. Conserva el plan, fuentes y tomas por separado para poder cambiar efectos sin volver a generar.
