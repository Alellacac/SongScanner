# Bienvenido a SongScanner - Àlex Llamas Cáceres

SongScanner coge una canción y la **separa en pistas**: voz, batería, bajo, guitarra, piano… Después puede **transcribir** cada pista a **MIDI** (las notas que suenan) y enseñártelas como **piano roll** y como **partitura**. Puedes escuchar cada instrumento solo, silenciar los que no quieras o escucharlos tocados por otro instrumento.

**Para qué sirve:** aprender a tocar una parte, practicar con la canción sin tu instrumento, estudiar un arreglo, sacar la letra con la voz aislada o comparar algoritmos de separación.

Todo funciona **en tu ordenador**: tus canciones no se envían a ningún sitio. Solo hace falta Internet la primera vez que usas un separador, para descargar su modelo (siempre se te pregunta antes).

> Avanza con **Siguiente** / **Anterior**, con las flechas ← → del teclado o haciendo clic en el **índice** de la izquierda. **Pantalla completa** (F5) lo agranda; Esc para salir.

---

# Un recorrido en 4 pasos

1. **Procesar** → elige una canción, el separador y si quieres MIDI. Pulsa *Procesar* y espera (la ventanita de abajo a la derecha te dice cuánto falta).
2. **Biblioteca** → aparece la canción. Elige la separación y pulsa *Abrir en el reproductor*.
3. **Reproductor** → escucha las pistas, mira el piano roll o la partitura y exporta lo que necesites.
4. **Evaluar** (opcional) → si tienes un dataset con las pistas reales, mide qué separador funciona mejor.

Mientras se procesa una canción puedes seguir escuchando otra: los trabajos van en segundo plano.

---

# El menú de la izquierda

| Botón | Para qué sirve |
|---|---|
| **Inicio** | Este manual, el vídeo explicativo y las preguntas frecuentes |
| **Biblioteca** | Las canciones que ya has procesado, con cada separación que hayas hecho |
| **Procesar** | Separar (y transcribir) una canción nueva |
| **Evaluar** | Medir y comparar separadores con un dataset |
| **Opciones** | Idioma, tema y colores, salida de audio y configuración avanzada |
| **Salir** | Cerrar la aplicación (si hay canciones sin guardar, se te pregunta) |

La canción abierta en el reproductor **sigue sonando** aunque cambies de pantalla. El vídeo de Inicio, también.

---

# Procesar · 1: la canción

Procesar va en **tres pasos**. Puedes ir con **Atrás / Siguiente** o pulsar directamente cualquier paso de la barra de arriba.

1. **Arrastra** las canciones al recuadro o pulsa **Elegir archivos…** (puedes elegir varias a la vez) o **Elegir carpeta…** (todas las de la carpeta). Vale casi cualquier formato: MP3, WAV, FLAC, OGG, M4A, AAC…
2. Si eliges **varias**, se procesan **una tras otra** con lo que elijas en los pasos siguientes.
3. ¿Quieres ir de una en una? El desplegable **De la última carpeta** te deja elegir la siguiente sin volver a buscarla.

Arriba a la derecha ves siempre **cuánto ocupará** el resultado en el disco.

---

# Procesar · 2: el separador

Un **separador** es el algoritmo (normalmente una red neuronal) que divide la canción en pistas.

**¿No sabes cuál elegir?** Arriba tienes tres **configuraciones recomendadas**: pulsa una y quedan puestos el separador y las pistas.

| Configuración | Separador | Para qué |
|---|---|---|
| **Velocidad** | Spleeter (4 pistas) | Lo más rápido |
| **Balanceado** | SCNet | Buena calidad en un tiempo razonable |
| **Calidad** | Mega 53 | La mejor calidad, y además guitarra y piano. Lento sin tarjeta gráfica |

Después puedes cambiar lo que quieras. Cada separador dice su estado:

- ✓ **listo**: se puede usar ya, sin conexión.
- ⬇ **falta descargar**: hay que bajar su modelo (se indica el tamaño). Se te pregunta al pulsar *Procesar*.
- ⚠ **falta instalar**: falta un componente. También se te pregunta antes.

| Separador | Pistas | Cuándo usarlo |
|---|---|---|
| **SCNet** (normal o *large*, a la derecha) | voz, batería, bajo, otros | Muy buena calidad; *large* es algo mejor y más lento |
| **Spleeter** (4 o 5 pistas) | voz, batería, bajo, otros (+ piano con 5) | El más rápido; calidad algo menor |
| **Mega 53** | hasta 53 instrumentos (guitarra, piano, cuerdas, metales…) | Cuando quieres un instrumento concreto. Lento sin tarjeta gráfica |

Debajo marcas **las pistas con las que te quedas**. Lo que no marques no se pierde: va a **Otros instrumentos**.

---

# Procesar · 3: encadenar separadores

Ningún separador es el mejor en todo. Por eso puedes **encadenarlos**: pulsa **Encadenar otro separador** y cada paso nuevo trabaja sobre lo que el anterior dejó en **Otros instrumentos**.

Ejemplo con Spleeter:

1. **Spleeter 4 pistas** → te quedas con *Voz*, *Batería* y *Bajo*.
2. **Mega 53** → sobre lo que queda, saca *Guitarra* y *Piano*.

Resultado: cada pista por separado y, al final, **Otros instrumentos** con lo que sobre. Las flechas ▲ ▼ de cada paso cambian el orden y la ✕ lo quita.

---

# Procesar · 4: MIDI, guardar y esperar

- **Transcribir al terminar de separar** crea el **MIDI** de cada pista. Con MIDI tendrás piano roll, partitura y sonido sintetizado. Si no lo marcas ahora, puedes hacerlo luego desde el reproductor (*Transcribir*).
- En el último paso ves un **resumen** de lo que has elegido.
- Pulsa **Procesar**: se te pregunta si quieres **guardar** el resultado en la biblioteca. Si eliges *No guardar*, puedes escucharlo igual y al salir de la aplicación se te pregunta otra vez.
- La **ventanita de progreso** (abajo a la derecha) dice cuánto llevas y **cuánto falta**. La primera vez con un separador lo calcula según avanza; después recuerda lo que tardó. Se puede arrastrar, minimizar y cancelar.
- ¿Ya hay algo en marcha? El botón dice **Añadir a la cola**: se procesará cuando acabe lo anterior (también vale para *Evaluar*). La ventanita dice cuántas hay **pendientes**.

---

# La biblioteca

Arriba eliges qué ver: **Canciones separadas** (las que has procesado) o **Evaluaciones** (las que guardaste al evaluar: una carpeta por evaluación, dentro sus modelos y en cada modelo sus canciones, que también puedes escuchar).

A la izquierda, tus canciones (busca por nombre arriba). A la derecha, la canción elegida:

- su duración y de dónde salió,
- **un botón por cada separación** que hayas hecho (puedes tener varias de la misma canción, con distintos separadores),
- en lila, si **está transcrita a MIDI**.

Pulsa **Abrir en el reproductor** (o doble clic en la canción). Las canciones **SIN GUARDAR** se marcan así hasta que decidas.

---

# El reproductor · 1: las pistas

Cada pista es una **ventana** que puedes arrastrar, sacar fuera, apilar en pestañas o cerrar. **Restablecer layout** (Ctrl + R) lo vuelve todo a su sitio.

En cada pista:

- **volumen**, **silencio** (altavoz) y **solo** (auriculares: solo suena esa),
- **Original / Sintetizado**: el audio separado, o su MIDI tocado por un instrumento que eliges debajo,
- la vista: **Ondas · Piano roll · Partitura**,
- **Duplicar pista**: una copia para oír la misma pista con otro instrumento (no ocupa disco).

El panel **Pistas que escuchas** resume qué suena. La barra de abajo controla la reproducción: **Espacio** reproduce o pausa y un **clic en la barra de tiempo** salta a ese punto.

---

# El reproductor · 2: piano roll y partitura

- **Piano roll**: cada nota es una barra (alto = nota, largo = duración). La **línea roja** marca lo que suena.
- **Seguir**: la línea roja se queda fija y la música pasa por debajo. Si mueves la vista con la rueda, se desactiva; púlsalo para volver. **Seguir en todas** lo reactiva en todas las pistas.
- **Zoom**: **+ / −** o **Ctrl + rueda**. **Mayús + rueda** sube y baja de octava.
- **Piano roll completo**: todas las pistas juntas, cada una de un color.
- **Partitura**: una aproximación escrita de las notas. El botón del porcentaje la ajusta al ancho.

---

# El reproductor · 3: exportar

| Botón | Qué hace |
|---|---|
| **Exportar MIDI** | Guarda el MIDI de cada pista («nombre - pista.mid») para abrirlo en otro programa |
| **Exportar piano rolls** | Copia las imágenes de los piano rolls |
| **Exportar mezcla** | Un WAV con solo las pistas que marques (p. ej. todo menos la guitarra, para tocar encima) |
| **Guardar en la biblioteca** | Conserva una canción que procesaste sin guardar |

**Salir de la canción** la cierra y vuelve a la lista.

---

# Evaluar · 1: qué es y qué necesitas

Evaluar sirve para **medir** lo bien que separa un modelo. Necesitas un **dataset con ground truth**: canciones de las que tienes la mezcla **y** cada pista por separado (MUSDB18, Slakh2100…). SongScanner separa la mezcla y compara el resultado con las pistas reales.

Va en pasos:

1. **Dataset**: elige la carpeta. Debajo verás cuántas canciones hay y qué pistas trae; desmarca las que no te interesen.
2. **Modelos**: uno o varios (hasta 6). Cada modelo puede ser un separador solo o una cadena.
3. **Evaluar**: cuántas canciones usar («Todas» o un número). Al pulsar se te dice el **tiempo** y el **espacio** previstos.

<!-- si: museval -->
En el último paso también puedes marcar **museval**, la medida de los artículos científicos (mucho más lenta).

<!-- fin -->
Con varios modelos, la ventanita dice **«modelo 1 de 3»**, cuánto falta del modelo actual y **cuánto en total**.

---

# Evaluar · 2: los resultados

- **Comparativa**: una columna por modelo, el mejor de cada pista y frases resumen como *«A es mejor que B en Voz (+1,4 dB)»*. Si la diferencia es menor de 2 dB, cuentan como **empate**.
- **Gráficos**: barras por pista (la zona sombreada es el **rango normal**), media, velocidad, y tartas de **quién gana** (los empates, rayados) y de **niveles**. *Guardar imagen* para tu memoria.
- A la derecha, el **detalle** del modelo elegido: **Lectura rápida** (cada medida con un punto de color), **Tabla** completa e **Informe completo**.

**Evaluaciones anteriores** (arriba a la derecha) abre lo que ya evaluaste: una evaluación, una **comparación** guardada o varias marcadas a la vez para compararlas.

---

# ¿Qué significan las cifras?

Todas están en **decibelios (dB)**: más alto es mejor.

- **SDR**: calidad global de la pista. Es la cifra principal.
- **SIR**: cuánto **se cuelan** otros instrumentos (p. ej. batería en la voz).
- **SAR**: **artefactos** del algoritmo (sonido metálico, burbujeo).
- **Capturado**: cuánto de la pista real se ha recuperado (0 dB = todo).
<!-- si: museval -->
- **SDR museval**: el SDR que usan los artículos científicos (BSS Eval v4). Más lento, pero comparable con lo publicado.
<!-- fin -->

Punto **verde** = normal o mejor · **amarillo** = algo por debajo · **rojo** = claramente por debajo. Los rangos son **orientativos**.

---

# Opciones

- **Idioma** de toda la interfaz.
- **Apariencia**: modo claro u oscuro, densidad (lo apretado que va todo) y fondo animado.
- **Colores**: cambia cualquier color del tema; *Restaurar colores* vuelve a los de serie.
- **Audio**: por dónde suena la música (altavoces, auriculares…). Cambia al momento.
- **Avanzado (.env)**: carpetas, dispositivo de cálculo y otros ajustes para usuarios avanzados. Se aplican al reiniciar.

---

# ¿Necesitas ayuda?

- Mira las **Preguntas frecuentes** (pestaña de arriba): tienen un índice y un buscador.
- Si algo falla, el registro está en la carpeta de datos de la aplicación (`logs`).

Recuerda: las separaciones, las transcripciones y las partituras son **aproximaciones**. Su calidad depende de la canción, de la grabación y del algoritmo. Úsalas como ayuda, no como verdad absoluta.
