# Informe de exploración de datos

## De 4,7 GB de estados financieros de la SEC a conclusiones de negocio

**Autor:** análisis de datos senior
**Fuentes:** SEC *Financial Statement Data Sets* (2025Q1–2026Q3) + `data/data.csv`
**Entregable técnico:** `Codigo/python.ipynb` (65 celdas, 24 visualizaciones, ejecutado de principio a fin)

---

## 1. Cómo empezó todo

El punto de partida era una carpeta con siete trimestres de datos de la SEC (`2025q1` … `2026q3`)
y un cuaderno `python.ipynb` que se detenía en la fase de limpieza: cargaba un `.txt` con pandas,
miraba tipos y columnas, y se interrumpía con un error (`df_pre["ddate"]` no existía).

La primera decisión fue **no seguir cargando ficheros de 3 GB con pandas**. Un solo `num.txt`
trimestral tiene millones de líneas; siete trimestres suman **25.826.602 filas**. Cargarlas en
memoria en cada sesión era inviable y, sobre todo, irrepetible.

### La decisión que cambió el proyecto: DuckDB

Se construyó **una base analítica persistente** (`data/edgar.duckdb`, 434 MB) que lee los `.txt`
tabulados directamente y los normaliza una sola vez. El proceso completo tarda **~16 segundos**.

Beneficios inmediatos:

- SQL sobre 25,8 millones de filas sin cargar nada en RAM.
- Auditorías reproducibles (no dependen de muestras).
- Separación limpia entre **almacenamiento** (caro) y **modelado** (barato e iterativo).

### El segundo conjunto de datos

Junto a los datos SEC apareció `data/data.csv`: **1.000.000 de movimientos de gasto** de una
operación empresarial (2023-01-01 → 2026-11-26). Se trató como un **dataset independiente** y se
auditó con el mismo rigor. El contraste entre ambos conjuntos es, en sí mismo, un hallazgo.

---

## 2. Qué contienen realmente los datos

Los *Financial Statement Data Sets* tienen cuatro tablas por trimestre:

| Tabla | Contenido | Grano |
|---|---|---|
| `sub` | Presentaciones (quién, qué formulario, cuándo) | 1 fila por `adsh` |
| `num` | Hechos numéricos XBRL | 1 fila por hecho |
| `pre` | Líneas de los estados financieros | 1 fila por línea |
| `tag` | Diccionario de etiquetas | 1 fila por etiqueta+versión |

**Dimensiones del universo:**

| Métrica | Valor |
|---|---|
| Presentaciones | 46.484 |
| Empresas distintas (`cik`) | 7.713 |
| Filas brutas en `num` | 25.826.602 |
| Filas en `pre` | 5.215.629 |
| Etiquetas en `tag` | 580.918 |
| Hechos filtrados a negocio | 6.158.876 |

**Composición por formulario:** 10-Q (28.310; 60,9 %), 10-K (10.706; 23,0 %), 20-F (2.042; 4,4 %),
6-K (1.219), 11-K (799), enmiendas 10-K/A (380) y 10-Q/A (346).

### Las trampas que había que desactivar

1. **`ddate` no es la fecha de presentación**, sino el cierre del periodo. Un mismo `ddate` aparece
   en varias presentaciones (la original y las comparativas posteriores).
2. **`qtrs` es duración, no número de trimestre**: `0` = saldo, `1` = trimestre, `3` = nueve meses,
   `4` = año.
3. **`segments` y `coreg`** distinguen consolidado de desagregado. Comparar empresas exige
   `segments=''` y `coreg=''`.
4. **No hay una única etiqueta de ingresos.** Cada empresa elige entre cuatro principales.

---

## 3. Auditoría de calidad: lo que no se ve en un `head()`

Antes de analizar se midió el dato. Resultados:

| Frente | Hallazgo |
|---|---|
| **Integridad física** | 162 líneas de 25,8 M con tabuladores embebidos (0,0006 %) |
| **Completitud** | 1.151.836 valores vacíos (**4,5 %** de media) |
| **Estandarización** | 3.398.832 hechos con etiqueta propietaria (**13,2 %** de media; 10–16 % por trimestre) |
| **Versionado** | 6.000–7.000 versiones de taxonomía distintas por trimestre |
| **Duplicidad** | 0 filas exactamente duplicadas tras normalizar y filtrar |

### La migración de taxonomía, visualizada

La SEC publica una nueva versión de US-GAAP cada año. Los datos muestran la transición en vivo:

| Trimestre | us-gaap/2024 | us-gaap/2025 | us-gaap/2026 | custom |
|---|---|---|---|---|
| 2025Q1 | 83,6 % | 0,0 % | 0,0 % | 14,9 % |
| 2025Q2 | 73,4 % | 9,8 % | 0,0 % | 15,9 % |
| 2025Q3 | 16,2 % | 72,5 % | 0,0 % | 11,3 % |
| 2025Q4 | 4,5 % | 85,4 % | 0,0 % | 10,1 % |
| 2026Q1 | 2,2 % | 82,8 % | 0,1 % | 14,8 % |
| 2026Q2 | 1,3 % | 68,1 % | 14,8 % | 14,4 % |
| 2026Q3 | 0,4 % | 16,1 % | 72,1 % | 11,3 % |

**Lectura:** la convivencia de versiones es la norma, no la excepción. Cualquier análisis que
asuma una taxonomía única fallará en la mitad de los trimestres.

### Etiquetas propietarias por sector (2026Q3)

Minería y Energía (25,2 %), Agricultura (15,8 %), Transporte (15,5 %) y Salud (15,3 %) son los
sectores más difíciles de comparar. Comercio Minorista (7,6 %) y Mayorista (8,5 %) son los más
estandarizados.

---

## 4. El modelado: donde se gana o se pierde el análisis

### 4.1 Deduplicación con `arg_max`

Una empresa reporta 2024 en su 10-K de 2024 y **vuelve a reportarlo** como comparativo en el 10-K
de 2025. Quedarse con la última aparición captura el comparativo (a veces incompleto). La solución:

```sql
arg_max(metrica, filed_date) FILTER (WHERE metrica IS NOT NULL)
```

Toma el valor **más reciente no nulo** de cada métrica. Combina la cifra definitiva (enmiendas) con
la cobertura del informe original.

### 4.2 Jerarquía de ingresos

1. `RevenueFromContractWithCustomerExcludingAssessedTax` (ASC 606)
2. `Revenues`
3. `RevenueFromContractWithCustomerIncludingAssessedTax`
4. `SalesRevenueNet`

Solo consolidado (`segments=''`, `coreg=''`, `uom='USD'`).

Distribución FY2025: 2.027 empresas usan `rev_ex` (10,70 billones), 1.426 usan `Revenues`
(10,22 billones), 314 usan `rev_incl` (0,70 billones) y 1.231 no reportan ingreso consolidado.

### 4.3 Años fiscales

**83,9 %** de las empresas cierra en diciembre, pero hay cierres en junio (224), septiembre (211),
abril (57), julio (54)… Comparar por calendario mezclaría ejercicios. Por eso el panel anual usa
`fy` + `ddate = period_date`.

### 4.4 El Q4 fantasma

Los 10-Q solo cubren Q1–Q3. Agregando `qtrs=1` directamente, 2025Q4 aparece con **2,02 billones**
frente a 5,54 de Q3: un desplome falso, porque solo incluye empresas con cierre no-diciembre
(877 presentaciones frente a ~3.700).

La solución es derivar:

```
Q4 2025 = FY2025 (qtrs=4) − 9M 2025 (qtrs=3)
```

Con Q4 derivado, la serie 2025 queda **monótona creciente**: 3,89 → 4,08 → 4,27 → **4,36 billones**.

### 4.5 Marca de fiabilidad

Se descartan observaciones imposibles: `|beneficio| > 20 × activos` o `ingresos > 10 × activos`.
Esto elimina errores de escala reales, como un 10-K/A que reportó el beneficio **en miles**.

---

## 5. Los hallazgos

### 5.1 Crecimiento anual FY2024 → FY2025

Sobre una **muestra emparejada** de **2.917 empresas** con ingresos positivos en ambos años:

| Métrica | Valor |
|---|---|
| Ingresos 2024 | 16,46 billones USD |
| Ingresos 2025 | 17,36 billones USD |
| **Crecimiento agregado** | **+5,44 %** |
| Crecimiento mediano | +4,87 % |
| Empresas que crecen | 65,5 % |
| Beneficio 2024 | 1.383 mil M |
| Beneficio 2025 | 1.480 mil M |
| **Crecimiento del beneficio** | **+7,10 %** |
| **Crecimiento mediano del beneficio** | **−6,10 %** |

La brecha entre el +7,1 % agregado y el −6,1 % mediano es el hallazgo central: **el crecimiento se
concentra en la cola grande**. La empresa típica gana menos que el año anterior.

### 5.2 Crecimiento por sector

| Sector | Empresas | Crecimiento | Mediana | Margen 2025 |
|---|---:|---:|---:|---:|
| Servicios | 514 | **+11,81 %** | +4,85 % | 16,55 % |
| Salud | 74 | +8,13 % | +10,59 % | 4,22 % |
| Finanzas y Seguros | 547 | +7,98 % | +5,60 % | 9,75 % |
| Comercio Minorista | 136 | +6,65 % | +4,39 % | 5,77 % |
| Minería y Energía | 136 | +5,82 % | +0,39 % | 11,60 % |
| Construcción | 41 | +4,73 % | +1,49 % | 6,13 % |
| Transporte y Serv. Públicos | 239 | +3,21 % | +4,23 % | 8,92 % |
| Manufactura | 1.157 | +2,52 % | +5,09 % | 6,88 % |
| Agricultura | 16 | +1,56 % | −0,76 % | 2,80 % |
| Comercio Mayorista | 57 | +1,56 % | +2,34 % | 1,49 % |

**Tecnología vs resto:** +13,77 % (431 empresas) frente a +4,59 % (2.486). La tecnología crece al
**triple** del resto de la economía.

### 5.3 La dimensión trimestral (panel balanceado de 6 trimestres)

2.585 empresas presentes en 2025Q1–2026Q2:

| Trimestre | Ingresos (billones) | QoQ |
|---|---:|---:|
| 2025Q1 | 3,76 | — |
| 2025Q2 | 3,95 | +5,00 % |
| 2025Q3 | 4,13 | +4,63 % |
| 2025Q4 | 4,21 | +1,92 % |
| 2026Q1 | 4,12 | −2,08 % |
| 2026Q2 | **4,55** | **+10,30 %** |

Crecimiento interanual: 2026Q1 **+9,64 %**, 2026Q2 **+15,17 %**.

**¿Quién empuja 2026Q2?**

| Grupo | Empresas | Interanual | Contribución al incremento |
|---|---:|---:|---:|
| Energía | 120 | **+46,66 %** | **28,9 %** |
| Tecnología | 380 | +20,85 % | 13,4 % |
| Resto | 2.085 | +10,82 % | 57,7 % |

Sin energía, el crecimiento baja a **+11,90 %**; sin energía ni tecnología, a **+10,82 %**.
La energía aporta **173,3 mil M** de los 599,1 mil M de incremento total, pese a ser una fracción
mínima del universo.

### 5.4 Rentabilidad: dos mundos en el mismo dataset

Ratios agregados FY2025 (denominadores no nulos):

| Ratio | Valor |
|---|---|
| Margen neto | 8,97 % |
| Margen operativo | 11,77 % |
| Margen bruto | 32,96 % |
| Conversión caja / beneficio | 1,49 |
| CAPEX / caja operativa | 0,38 |
| I+D / ingresos | 11,37 % |
| Tasa impositiva efectiva | 19,14 % |

Distribución del margen neto (3.652 empresas): p10 **−433,5 %**, p25 −34,1 %, **mediana +1,0 %**,
p75 +10,6 %, p90 **+24,3 %**. El **47,1 %** pierde dinero.

**El margen agregado (8,97 %) es ocho veces la mediana (1,0 %).** El beneficio está hiperconcentrado:
el *top 10* se lleva el **30,8 %** del beneficio total y el **26,9 %** del positivo. En ingresos, el
*top 10* concentra el 18,3 %, el *top 50* el 41,0 % y el *top 100* el 53,5 %.

### 5.5 Reparto del pastel por sector

| Sector | Peso ingresos | Peso beneficio | Beneficio (mil M) |
|---|---:|---:|---:|
| Manufactura | 33,7 % | 32,3 % | 626 |
| Servicios | 11,9 % | **24,4 %** | 472 |
| Finanzas y Seguros | 18,0 % | 18,4 % | 357 |
| Transporte y Serv. Públicos | 11,4 % | 11,3 % | 220 |
| Comercio Minorista | 14,0 % | 8,6 % | 167 |
| Minería y Energía | 1,9 % | 2,4 % | 46 |
| Construcción | 1,4 % | 1,0 % | 20 |
| Comercio Mayorista | 6,2 % | **0,8 %** | 16 |
| Salud | 1,3 % | 0,6 % | 12 |
| Agricultura | 0,2 % | 0,1 % | 2 |

**Servicios** es la anomalía positiva (11,9 % de ingresos, 24,4 % del beneficio).
**Comercio Mayorista** es el extremo opuesto (6,2 % de ingresos, 0,8 % del beneficio).

### 5.6 Fragilidad financiera

Sobre 4.998 empresas FY2025:

| Señal | Empresas | % |
|---|---:|---:|
| Pérdidas | 2.354 | **47,4 %** |
| Patrimonio negativo | 795 | **16,4 %** |
| Caja operativa negativa | 2.004 | **41,3 %** |
| **Zona crítica** (ambas) | **585** | — |

Por sector, **Manufactura** concentra la fragilidad absoluta (63,3 % con pérdidas, 54,5 % con caja
negativa), impulsada por la biotecnología pre-ingresos (SIC 2834/2836). **Servicios** tiene el mayor
porcentaje de patrimonio negativo (25,1 %).

El patrimonio negativo **no siempre es distress**: AbbVie (−3,3 mil M), Philip Morris (−10,0),
McDonald's (−1,8), Lowe's (−9,9) y Starbucks (−8,1) lo tienen por recompras y dividendos. La bandera
hay que leerla junto con la caja.

**Peor conversión beneficio→caja:** Sunrun (conversión −0,94), FTAI Aviation (−0,62), Novavax (−0,56):
beneficio contable positivo con caja operativa negativa.

### 5.7 Inversión en I+D

| Empresa | I+D (mil M) | Intensidad |
|---|---:|---:|
| Alphabet | 61,1 | 15,2 % |
| Meta | 57,4 | **28,5 %** |
| Apple | 34,5 | 8,3 % |
| Microsoft | 32,5 | 11,5 % |
| Merck | 15,8 | 24,3 % |
| Intel | 13,8 | 26,1 % |
| Broadcom | 11,0 | 17,2 % |

La intensidad de I+D **no depende del tamaño**: conviven gigantes con 8 % y empresas pequeñas con
40 %. El gasto agregado equivale al 11,4 % de los ingresos de quienes lo reportan.

### 5.8 La letra pequeña: fiabilidad contable

**Cambios de etiqueta fabrican crecimiento.** 75 empresas cambiaron de etiqueta de ingresos entre
2024 y 2025; su crecimiento mediano es **27 %** frente al **11 %** del resto, y el 48 % tiene cambios
extremos (>30 %) frente al 23 %.

Ejemplos: Mesa Air Group (+251,9 %), Core Natural Resources (+86,2 %), Sonoco (+41,7 %).

**Reexpresiones.** De 4.986 periodos con varias presentaciones, **367 (7,36 %)** cambian de valor.
Las mayores discrepancias: Owens & Minor (+290,6 %), CommScope (+328,3 %), DuPont (hasta +90,2 %).

**Ley de Benford.** χ² = 4,27 con 8 grados de libertad, **p = 0,83**. No se rechaza la hipótesis de
Benford: los dígitos de los ingresos se comportan como datos contables genuinos.

**Retrasos de presentación:**

| Formulario | Mediana | P90 | > 45 días |
|---|---:|---:|---:|
| 10-Q | 38 días | 45 | 8,5 % |
| 10-K | 65 días | 92 | 90,4 % |
| 20-F | 112 días | 135 | 98,8 % |

**Enmiendas:** 843 de 41.901 presentaciones (**2,0 %**).

**Errores de escala.** El caso extremo: Day One Biopharmaceuticals reportó un beneficio de
**−107.322 M** en un 10-K/A (cifras en miles). La marca `is_reliable` lo descarta.

---

## 6. El segundo dataset: `data.csv`

### 6.1 Lo que está bien

- 1.000.000 de filas, 25 columnas, **sin nulos** y **sin duplicados**.
- Fechas coherentes con `anio` y `mes` (0 discrepancias).
- Importes **exactamente consistentes**: `cantidad × costo_unitario = monto_original` y
  `monto_original × tipo_cambio = monto_soles` (error máximo 0,005, solo redondeo).
- Regla perfecta categoría → tipo de gasto (10 categorías, sin excepciones).
- Tipo de cambio USD realista (3,55–3,85).

### 6.2 Lo que está mal (y es grave)

| Prueba | Resultado | Interpretación |
|---|---|---|
| Presupuesto vs gasto (fila) | r = **−0,0015** | **Ruido aleatorio** |
| Presupuesto mensual | varía fila a fila 25.000–900.000 | No es un presupuesto |
| Ratio gasto/presupuesto | 0,104–0,110 (plano) | Solo escala con el nº de filas |
| HHI de proveedores | **0,0067** | 150 proveedores atomizados |
| Top 5 proveedores | 3,6 % del gasto | Sin poder de negociación |
| Gasto fin de semana | ≈ días laborables | Sin patrón operativo |
| Urgencia vs monto | diferencia < 1 % | Independientes |
| Estado vs monto | diferencia < 1 % | Independientes |
| Estacionalidad mensual | plana (salvo diciembre) | Sin ciclo real |

**Única señal "real":** CAPEX tiene costo unitario mediano de 8.107,76 y cantidad 4,5; OPEX, 54,81 y
250,38. Pocas unidades caras vs muchas baratas. Es la única estructura con lógica de negocio.

### 6.3 Veredicto

`data.csv` es un **dataset sintético**. Los importes cuadran, pero el presupuesto, la estacionalidad,
la concentración de proveedores y la relación urgencia-importe son aleatorios.

**Consecuencia práctica:** **no usar `presupuesto_mensual_soles`** para ningún cálculo de desviación
presupuestaria. Cualquier informe que lo haga producirá conclusiones sin sentido.

---

## 7. Decisiones metodológicas que cambiaron los resultados

Estas son las correcciones que evitaron conclusiones falsas:

1. **Deduplicar por `arg_max` + `FILTER (WHERE NOT NULL)`.** Sin esto, los comparativos de años
   posteriores sobrescribían observaciones completas.
2. **Derivar Q4 = FY − 9M.** Sin esto, 2025Q4 parecía un colapso de −64 %.
3. **Muestra emparejada.** Sumar universos distintos mezcla composición con crecimiento.
4. **Denominadores no nulos en ratios.** El margen bruto solo sobre quien reporta coste de ventas.
5. **Excluir Finanzas de los análisis de margen por ingresos** (cobertura del 45,9 %).
6. **Marca `is_reliable`.** Sin ella, un solo error de escala movía el beneficio agregado en
   −107 mil M.
7. **Detectar cambios de etiqueta.** Sin esto, 75 empresas aparecían creciendo al doble de lo real.

---

## 8. Limitaciones

- **Cobertura de ingresos del ~71 %.** Bancos y SPAC quedan fuera de los agregados de facturación.
- **Sesgo de composición.** El panel emparejado lo mitiga, no lo elimina.
- **Años fiscales no-diciembre (16,1 %).** El panel trimestral es exacto para cierres de diciembre;
  para el resto es aproximado.
- **Etiquetas propietarias (13,2 %).** No se mapean a conceptos estándar.
- **Cifras nominales en USD.** Sin ajuste por inflación ni tipo de cambio.
- **`data.csv` no es operativo.** Describe un generador, no una empresa.

---

## 9. Conclusiones

1. **El crecimiento de 2025 es real pero estrecho:** +5,44 % agregado, +4,87 % mediano, con el
   beneficio mediano cayendo −6,1 %. La media y la mediana cuentan historias opuestas.
2. **La tecnología crece al triple** (+13,77 % vs +4,59 %) y **la energía explica el 28,9 %** del
   crecimiento del último trimestre.
3. **La rentabilidad está hiperconcentrada:** margen agregado 8,97 %, mediana 1,0 %, 47,1 % con
   pérdidas, *top 10* con el 30,8 % del beneficio.
4. **La fragilidad es sistémica:** 16,4 % con patrimonio negativo, 41,3 % quemando caja, 585 en zona
   crítica.
5. **El dato es utilizable pero exige auditoría:** líneas corruptas, 4,5 % de vacíos, 13,2 % de
   etiquetas propias, 7,36 % de reexpresiones, cambios de etiqueta que fabrican crecimiento y
   errores de escala reales. Benford valida la población (p = 0,83).
6. **`data.csv` es sintético:** importes coherentes, presupuesto aleatorio. No sirve para gestión.

> **La lección de fondo:** en datos financieros, la diferencia entre un análisis correcto y uno
> vistoso pero falso está en las decisiones de modelado —deduplicación, derivación de Q4, muestra
> emparejada, denominadores no nulos y control de escala—, no en los gráficos.

---

## Anexo: reproducibilidad

| Elemento | Valor |
|---|---|
| Fuente | SEC Financial Statement Data Sets, 2025Q1–2026Q3 |
| Volumen bruto | 4,7 GB · 25.826.602 filas en `num` |
| Base analítica | `data/edgar.duckdb` (434 MB) |
| Construcción | ~16 s |
| Hechos filtrados | 6.158.876 |
| Empresas | 7.713 |
| Presentaciones | 46.484 |
| Entorno | Python 3.13 · DuckDB 2.0 · pandas 2.2 · matplotlib 3.11 · seaborn 0.13 |
| Cuaderno | `Codigo/python.ipynb` (65 celdas, 24 gráficos, 0 errores) |

Para reconstruir: borrar `data/edgar.duckdb` y ejecutar la celda de la sección 3 del cuaderno.
