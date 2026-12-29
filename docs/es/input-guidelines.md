# Pautas de entrada

LevantIA no exige formato, plantilla ni productor. Estas pautas solo afectan a qué se
puede leer y a lo bueno que puede salir el resultado.

## Qué se lee

- La documentación de cada sistema va en su propia carpeta bajo `source/`, por ejemplo
  `source/<nombre-del-sistema>/`. Se admiten subcarpetas.
- Formatos legibles: Markdown (`.md`, `.markdown`) y texto plano (`.txt`) en UTF-8.
- Todo lo demás (Word, PDF, hojas de cálculo, imágenes, HTML) aparece como no
  analizado. Si tiene contenido, conviértelo antes a Markdown. Los originales pueden
  quedarse en la carpeta: se informan, no se leen.
- Los ficheros ocultos se ignoran. Los enlaces simbólicos se rechazan.

## Qué hace mejor un levantamiento

Cuanto más digan las fuentes sobre el comportamiento, menos preguntas quedan abiertas:

- quién hace qué (personas, roles, unidades), no solo qué guarda el sistema;
- condiciones y resultados, errores y cómo se tratan;
- estados y qué hace pasar a un objeto de uno a otro;
- intercambios con otros sistemas y cuál es la fuente fiable;
- volúmenes, frecuencias, calendarios;
- qué está vigente y qué es histórico.

Las fuentes organizadas por programa o por tabla, muy repetitivas o compuestas sobre
todo de listas de campos sirven: el contenido técnico se aparta y el comportamiento se
reagrupa por proceso de negocio. Simplemente dejan más huecos.

## Qué no poner en el conjunto de fuentes

- Resultados de ejecuciones anteriores de LevantIA.
- Secretos o credenciales.
- Documentación de otro sistema: usa otra carpeta y otra ejecución.

## Si cambian las fuentes

Una ejecución queda ligada a los bytes de sus fuentes. Añadir, quitar o editar un
documento exige una ejecución nueva.
