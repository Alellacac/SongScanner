# Preguntas frecuentes

## Empezar

### ¿Hace falta Internet?
Solo la primera vez que uses un separador o un transcriptor, para descargar su modelo o instalar un componente. Siempre se te pregunta antes. Después todo funciona sin conexión.

### ¿Se envían mis canciones a algún sitio?
No. Todo se procesa en tu ordenador.

### ¿Qué formatos de audio acepta?
MP3, WAV, FLAC, OGG, M4A, AAC y los que pueda leer FFmpeg.

## Procesar

### ¿Puedo procesar varias canciones a la vez?
A la vez no (los modelos ya usan todo el procesador), pero sí **una tras otra**: elige varias canciones o una carpeta en *Procesar*, o pulsa **Añadir a la cola** mientras se procesa otra. Mientras tanto puedes escuchar y explorar otras canciones.

### ¿Qué separador elijo?
Si dudas, usa las configuraciones recomendadas de Procesar (Velocidad, Balanceado, Calidad). **Spleeter** es el más rápido, con algo menos de calidad. **SCNet** da muy buena calidad en voz, batería y bajo en un tiempo razonable (*large* algo mejor y más lento). **Mega 53** separa muchos más instrumentos (guitarra, piano…), pero es mucho más lento sin una tarjeta gráfica potente.

### ¿Qué es encadenar separadores?
Usar un segundo separador sobre lo que el primero dejó en «Otros instrumentos». Por ejemplo, Spleeter para la voz, la batería y el bajo, y después Mega 53 para la guitarra.

### ¿Cuánto ocupa una canción procesada?
Unos 10 MB por minuto y por pista. Una canción de 4 minutos con 5 pistas ≈ 200 MB. Antes de guardar se te indica la cifra.

### Elegí «No guardar», ¿qué pasa al salir?
Se te pregunta si quieres guardar las canciones procesadas sin guardar o borrarlas para liberar espacio.

### ¿Cuánto va a tardar?
Mientras se procesa, la ventanita de abajo a la derecha dice cuánto llevas y **cuánto falta**. La primera vez con un separador lo calcula según avanza la barra; después, también con lo que tardó las veces anteriores.

## Reproductor

### ¿Por qué la mezcla original empieza silenciada?
Porque es la suma de las pistas: si sonaran juntas se oiría el doble de fuerte.

### El piano roll ha dejado de seguir la canción
Al mover la vista a mano se desactiva **Seguir**. Púlsalo (o **Seguir en todas** en la barra superior).

### No puedo hacer clic tras arrastrar una ventana
Espera un segundo: la aplicación lo detecta y lo arregla sola. Si no, pulsa **Ctrl + R**.

### ¿Cómo exporto solo algunas pistas?
Pulsa **Exportar mezcla** en la barra de arriba del reproductor, marca las pistas y elige el archivo.

### ¿Puedo escuchar la misma pista con dos instrumentos?
Sí: **Duplicar pista** crea una copia (no ocupa disco). En la copia elige otro instrumento en **Sintetizado**.

## Evaluar

### ¿Qué es un dataset con ground truth?
Una colección de canciones de las que se tienen las pistas reales por separado (por ejemplo, MUSDB18). Sirve para medir la calidad de un separador.

<!-- si: museval -->
### ¿Qué diferencia hay entre el SDR y el SDR de museval?
El SDR de la aplicación se calcula sobre toda la canción y es rápido. El de **museval** (BSS Eval v4) permite pequeñas correcciones de ecualización, mide por ventanas de 1 segundo y es el que publican los artículos. Es mucho más lento.

<!-- fin -->
### ¿Puedo ver evaluaciones antiguas?
Sí: botón **Evaluaciones anteriores**, arriba a la derecha. Las comparaciones de varios modelos también se guardan y salen como «Comparación: …». Elige varias para compararlas juntas.

### ¿Cómo cambio los altavoces o auriculares?
**Opciones → Audio → Salida**. Se aplica al momento, también si está sonando. Si acabas de conectar algo, pulsa **Actualizar**.

## Problemas

### La aplicación se ha cerrado sola
Mira el archivo `gui_crash.log` en la carpeta de registros (por defecto `data/logs/`).

### Dice que falta FluidSynth
Es necesario para la versión **Sintetizada**. La aplicación te ofrece instalarlo; en Linux también puedes instalar `libfluidsynth3`.
