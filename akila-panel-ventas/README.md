# Panel de ventas · Proyecto Akila

Tablero para que dirección entienda de un vistazo cómo va la venta de un proyecto de vivienda:
qué se ha vendido, qué queda, a qué ritmo, qué producto rota y cuál no, y cuándo entra la caja.

Construido con **Python, Streamlit, pandas y Plotly**. Lee el archivo `data/apartamentos_akila.csv`
(457 apartamentos) y se ejecuta en el navegador con un solo comando.

![Panel](docs/panel.png)

![Propuesta](docs/propuesta.png)

## Ejecutarlo

Requisitos: Python 3.10 o superior y Git.

```bash
git clone https://github.com/jnovoa10112015-stack/akila-panel-ventas.git
cd akila-panel-ventas
python -m venv .venv
```

Activar el entorno virtual:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate
```

Instalar dependencias y arrancar:

```bash
pip install -r requirements.txt
streamlit run app.py
```

Se abre solo en `http://localhost:8501`. Si no se abre, copia esa dirección en el navegador.

Para correr las pruebas:

```bash
pytest -q
```

## Qué muestra

**Pestaña "Panel": los cinco apartados solicitados**, y nada más, para que se encuentren de inmediato:

| Apartado | Dónde está |
|---|---|
| Ventas por semana (número o valor) | Gráfico principal, con acumulado; se cambia entre unidades y COP |
| Apartamentos vendidos | Indicador superior |
| Tipos de apartamento vendidos (cuántos y % sobre ventas) | Tabla a la derecha del gráfico |
| Apartamentos disponibles | Indicador superior |
| Variedad de producto (tipos distintos) | Indicador superior |

**Pestaña "Propuesta: de reportar a decidir"** (no estaba en el encargo; es la respuesta construida a
"¿cómo optimizarías este proceso de reportaje?"). Se lee de arriba hacia abajo:

1. **Punto de equilibrio de la fiducia**, el dato que manda en preventa: una barra con lo vendido, la meta
   pactada (configurable en la barra lateral, porque cada proyecto la pacta distinto) y cuánto falta en pesos.
   Debajo, *cómo cerrar la brecha*: cuántas unidades de cada tipo la cubren a su precio promedio y cuánto
   tardaría al ritmo actual de ese tipo. El camino más corto queda resaltado.
2. **Decisiones**: cuatro tarjetas con *qué decidir* y *qué haría* (cerrar el punto de equilibrio con una
   promoción puntual, subir precio donde rota bien y hay más valor disponible, concentrar comercial en el más
   lento, alinear el plan financiero de obra con las entregas). El "por qué" con los datos está en un desplegable.
3. Desplegables: indicadores del sector (rotación de inventario con la definición de Camacol y la referencia
   nacional, velocidad de comercialización, desistimientos sin dato con la referencia del 21 %, unidades terminadas
   por vender), rotación por tipo, caja por trimestre, y "lo que los datos no dicen".

**Pestaña Calidad de datos**: cada regla de validación que se dispara, cuántas filas afecta y qué hace el tablero.

Filtros (barra lateral): torre, tipo de apartamento y rango de fechas de venta. La fecha de corte es la
última venta registrada y se mueve sola cuando el archivo se actualiza.

## Decisiones de diseño

- **El tablero no corrige ni borra datos en silencio.** Todo lo que normaliza o detecta queda visible en
  "Calidad de datos". Un número que no se puede explicar no sirve para decidir.
- **La unidad de conteo es `id`**, que es único. El archivo trae 109 códigos de apartamento repetidos
  (266 filas) con tipo, área y precio distintos entre sí; por ejemplo, un mismo código figura como
  2 Alcobas de 80 m² y como Penthouse de 159 m². Deduplicar por código habría borrado ventas reales, así que
  se cuenta cada fila y se reporta el hallazgo para que Akila revise la codificación en la fuente.
- **Las lecturas son reglas, no IA.** Para sumar, comparar y clasificar, las reglas son más baratas, auditables
  y no se equivocan. La IA se reserva para donde aporta (ver siguiente sección).
- **Vocabulario del sector.** Rotación de inventario, velocidad de comercialización, UTV y punto de equilibrio
  siguen las definiciones de Camacol (Coordenada Urbana) y de la fiducia inmobiliaria, para que el tablero se lea
  igual que los informes que dirección ya recibe del gremio.
- El enunciado menciona el tipo *Ático*; el archivo trae *Penthouse*. Se muestra tal como viene.
- Las proyecciones de caja usan un supuesto explícito (contado al vender, crédito al entregar). Sirven para
  dimensionar, no reemplazan el flujo de caja contable.

## Estructura

```
app.py                  Interfaz (Streamlit)
src/datos.py            Carga, normalización y reglas de validación
src/metricas.py         Indicadores y lecturas para dirección
tests/test_metricas.py  Pruebas sobre el archivo real
data/apartamentos_akila.csv
docs/panel.png
```

Para usarlo con otro proyecto basta reemplazar el CSV manteniendo las mismas columnas. Las validaciones
avisan si falta alguna.

## Cómo optimizaría el proceso de reportaje

Hoy alguien exporta un CSV, lo abre en Excel y arma el informe a mano. El tablero resuelve la parte visible,
pero el proceso mejora de verdad cuando:

1. **Se conecta a la fuente.** En lugar de un CSV exportado a mano, el tablero lee directamente del sistema
   de ventas (o de una hoja compartida que comercial ya mantiene). El informe deja de tener fecha de
   vencimiento.
2. **Los datos se validan al entrar, no al reportar.** Las mismas reglas de la pestaña "Calidad de datos"
   corren cada vez que llega un registro y avisan a quien lo cargó. Los códigos repetidos del archivo actual
   no habrían llegado hasta dirección.
3. **El informe llega solo.** Un resumen semanal automático (correo o mensaje) con las cinco cifras y las
   lecturas del panel, para el gerente que no abre tableros. Aquí sí aporta un modelo de lenguaje: redactar
   en dos párrafos "qué cambió esta semana y por qué" a partir de las cifras ya calculadas.
4. **Metas y alertas.** Ritmo objetivo por tipo y alerta cuando un producto lleva N semanas sin venderse o
   cuando la caja proyectada de un trimestre cae por debajo del plan de obra.
5. **Desistimientos como dato de primera clase.** Hoy no están en el archivo. Registrarlos permite medir el
   avance neto de ventas y anticipar caja; el triaje de correos del Ejercicio 1 ya detecta cuando un cliente
   pide desistir.
6. **Contexto externo (siguiente fase).** Comparar rotación, ritmo y precio por m² con el mercado de la zona
   usando Coordenada Urbana de Camacol (ventas de la competencia por zona, tipo y rango de precio), Galería
   Inmobiliaria (precios) y los planes parciales de renovación urbana del POT para evaluar tierras. Con eso el
   panel pasa de "cómo vamos" a "cómo vamos frente al mercado y dónde crecer".

El principio es el mismo que en el triaje de correos: reglas fijas para lo mecánico, IA solo donde hay que
interpretar o redactar, y la decisión siempre en manos de una persona con la información ordenada delante.
