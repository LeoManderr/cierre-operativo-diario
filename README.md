# Cierre operativo diario

Automatiza el cierre de caja de una pizzería: valida los pedidos del día,
separa los que necesitan revisión humana y deja un reporte listo para leer
a la mañana siguiente.

Corre solo todas las noches a las 23:30.

---

## El problema

El cierre se hacía a mano en una planilla y llevaba unos 45 minutos por
noche: contar pedidos, sumar facturación, cruzar medios de pago y detectar
los registros mal cargados. Los errores de carga se descubrían tarde o no
se descubrían.

## Qué hace

Lee el archivo de pedidos del día y, antes de contar nada, valida cada
registro. Los que pasan se suman al cierre; los que no, se apartan en un
archivo separado con el motivo.

### Validaciones que aplica

| Situación | Qué hace |
|---|---|
| Pedido pendiente | No se factura, se marca como incidencia |
| Pedido cancelado | No se factura, se marca como incidencia |
| `total` no coincide con `cantidad × precio_unitario` | Se aparta, se informa la diferencia |
| Falta un campo obligatorio (`cantidad`, `precio_unitario`, …) | Se aparta, se indica qué campo falta |

## Cómo se corre

```bash
python cierre_diario.py
```

Lee `pedidos_del_dia.csv` desde la carpeta del proyecto. No modifica el
archivo de entrada ni el de respaldo: solo lee y escribe en `outputs/`.

## Qué produce

Tres archivos en `outputs/`:

**`reporte_cierre_diario.md`** — el cierre legible: filas procesadas,
registros válidos, facturación válida, incidencias detectadas y ventas
abiertas por medio de pago.

**`pedidos_para_revisar.csv`** — solo los pedidos que no pasaron validación,
con el motivo de cada uno. Es la lista de trabajo de la mañana siguiente.

**`registro_ejecucion.txt`** — la bitácora de la corrida. Si algo falla,
acá queda escrito qué archivo o qué paso falló. El script no inventa
resultados cuando hay un error: lo registra y lo informa.

### Ejemplo de una corrida real

```
Filas procesadas ....... 17
Registros válidos ...... 13
Incidencias ............  4
Facturación válida ..... $88.000,00
  de los cuales
  transferencia ........ $47.500,00
```

Las cuatro incidencias de esa noche:

```
PED007  pendiente, no se factura
PED008  cancelado, no se factura
PED009  total inconsistente (3 × 4500 = 13500, informado 12000)
PED010  falta el campo cantidad
```

## Limitaciones conocidas

**No detecta precios fuera de rango.** La validación compara que
`cantidad × precio_unitario` dé el `total` informado, pero no compara el
precio contra el resto de las ventas del mismo producto. Un pedido cargado
con un precio unitario del doble de lo habitual pasa la validación, porque
la multiplicación interna cierra igual.

Apareció en una corrida real: un pedido de Pizza Muzzarella a $9.000 la
unidad cuando las otras cinco ventas del mismo producto ese día fueron a
$3.500. Representaba el 20 % de la facturación de la jornada.

La próxima versión compara cada precio unitario contra la mediana del
producto en el mismo archivo y marca los que se alejan demasiado.

## Estructura

```
cierre-diario-pizzeria-cowork/
├── cierre_diario.py              # el script
├── pedidos_del_dia.csv           # entrada del día
├── pedidos_del_dia_backup.csv    # respaldo, nunca se modifica
├── CLAUDE.md                     # instrucciones de la tarea programada
└── outputs/
    ├── reporte_cierre_diario.md
    ├── pedidos_para_revisar.csv
    └── registro_ejecucion.txt
```

## Stack

Python · CSV · tareas programadas · validación de datos

---

Leonardo José Malavé — [leomanderr.github.io](https://leomanderr.github.io)
