# Análisis Financiero Integral de la SEC

### De 4,7 GB de estados financieros XBRL a conclusiones de negocio

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![DuckDB](https://img.shields.io/badge/DuckDB-2.0-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![Jupyter](https://img.shields.io/badge/Jupyter-Notebook-F37626?logo=jupyter&logoColor=white)](https://jupyter.org/)
[![Datos](https://img.shields.io/badge/Datos-5.4%20GB%20en%20Releases-2E5EAA)](https://github.com/Fabian1808/Analisis_Financiero_Integral_SEC/releases/latest)
[![Licencia](https://img.shields.io/badge/Licencia-MIT-17B890)](LICENSE)
[![CI](https://github.com/Fabian1808/Analisis_Financiero_Integral_SEC/actions/workflows/ci.yml/badge.svg)](https://github.com/Fabian1808/Analisis_Financiero_Integral_SEC/actions/workflows/ci.yml)

Análisis completo de los **Financial Statement Data Sets** publicados por la *U.S. Securities and
Exchange Commission* (SEC) en siete trimestres consecutivos (**2025Q1 → 2026Q3**): 46.484
presentaciones, 7.713 empresas y **25,8 millones de hechos contables**.

El proyecto construye una base analítica en DuckDB, un panel anual y un panel trimestral
balanceado, y responde preguntas de negocio sobre crecimiento, rentabilidad, riesgo y calidad del
dato. Incluye además la auditoría de un segundo conjunto de datos (`data/data.csv`, 1.000.000 de
movimientos de gasto).

![Vista previa del análisis](docs/preview.png)

📄 **[Informe ejecutivo en HTML](docs/informe_ejecutivo.html)** — resumen narrativo con 6 figuras
extraídas del notebook ejecutado (sin descargar los datos).

*Crecimiento por sector · serie trimestral balanceada · distribución del margen neto · reparto del
beneficio.*

---

## Índice

- [Resumen ejecutivo](#resumen-ejecutivo)
- [Contenido del repositorio](#contenido-del-repositorio)
- [Inicio rápido](#inicio-rápido)
- [Los datos](#los-datos)
- [Metodología](#metodología)
- [Resultados](#resultados)
- [El segundo dataset: `data.csv`](#el-segundo-dataset-datacsv)
- [Limitaciones](#limitaciones)
- [Fuente y licencia](#fuente-y-licencia)

---

## Resumen ejecutivo

**1. El crecimiento de 2025 es real pero estrecho.** Sobre una muestra emparejada de 2.917
empresas, los ingresos pasan de **16,46 → 17,36 billones de USD (+5,44 %)**. La mediana crece
**+4,87 %** y el **65,5 %** factura más que el año anterior. Pero el beneficio neto agregado apenas
sube **+7,1 %** y la **mediana cae −6,1 %**: el crecimiento se concentra en la cola grande.

**2. La tecnología duplica el ritmo del resto** (+13,77 % vs +4,59 %). En el trimestre más
reciente (2026Q2), la **energía** explica por sí sola el **28,9 %** del crecimiento interanual,
pese a representar una fracción mínima de la facturación.

**3. La rentabilidad es una historia de dos mundos.** El margen neto agregado es **8,97 %**, pero
la empresa mediana gana apenas **1,0 %** y el **47,1 %** de las compañías con ingresos reporta
pérdidas. El 10 % superior supera el **24 %** de margen.

**4. La fragilidad financiera es masiva:** el **47,4 %** pierde dinero, el **16,4 %** tiene
patrimonio negativo, el **41,3 %** quema caja operativa y **585 empresas** combinan patrimonio
negativo con caja operativa negativa.

**5. La calidad del dato exige auditoría explícita.** Líneas corruptas, valores vacíos, etiquetas
propietarias, cambios de etiqueta que fabrican crecimientos falsos, reexpresiones y hasta un estado
financiero reportado en miles. Todo se documenta y se corrige con reglas reproducibles.

| Indicador | Valor |
|---|---|
| Presentaciones procesadas | 46.484 |
| Empresas distintas | 7.713 |
| Hechos contables filtrados | 6.158.876 |
| Ingresos FY2025 (muestra limpia) | 17,36 billones USD |
| Crecimiento agregado FY2024→FY2025 | **+5,44 %** |
| Margen neto agregado / mediano | 8,97 % / 1,0 % |
| Empresas con pérdidas | 47,4 % |
| Conformidad con la ley de Benford | χ² = 4,27 · p = 0,83 |

---

## Contenido del repositorio

```
Analisis_Financiero_Integral_SEC/
├── Codigo/
│   └── python.ipynb              # Cuaderno principal: 65 celdas, 24 gráficos, ejecutado
├── legacy/
│   └── python_original.ipynb     # Punto de partida archivado (exploración inicial)
├── scripts/
│   ├── descargar_datos.py        # Descarga y descomprime los datos del release
│   ├── comprimir_datos.py        # Regenera los .zip publicados como assets
│   └── publicar_release.py       # Crea el release y sube los assets
├── data/                         # (no versionado) datos; se descargan con el script
├── docs/
│   ├── preview.png               # Vista previa de los gráficos
│   ├── informe_ejecutivo.html    # Informe ejecutivo navegable (6 figuras del notebook)
│   └── figuras/                  # PNG originales extraídos de Codigo/python.ipynb
├── Informe_Exploracion_Datos.md  # Informe narrativo: cómo empezó y qué se descubrió
├── Relacion.dbml                 # Esquema del modelo de datos de la SEC
├── Relacion.dbdiagram            # Diagrama de relaciones
├── CHECKSUMS.sha256              # Huellas SHA-256 de los .zip del release
├── tests/test_repo.py            # Integridad: notebook, checksums y scripts (sin descargar datos)
├── ruff.toml                     # Configuración de lint (Ruff)
├── .github/workflows/ci.yml      # CI con Ruff y pytest
├── requirements.txt
├── LICENSE
└── README.md
```

---

## Inicio rápido

### 1. Clonar e instalar

```bash
git clone https://github.com/Fabian1808/Analisis_Financiero_Integral_SEC.git
cd Analisis_Financiero_Integral_SEC

python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Descargar los datos (5,4 GB)

Los datos **no están versionados en Git** (superan los límites de GitHub). Viajan como *assets* del
release y se reconstruyen con un comando:

```bash
python scripts/descargar_datos.py
```

El script descarga cada `.zip`, verifica el tamaño, lo descomprime en `data/` y comprueba que los
ficheros esperados existen. Admite descargas parciales:

```bash
python scripts/descargar_datos.py --solo sec-2026q3 data-csv
python scripts/descargar_datos.py --conservar   # conserva los .zip
python scripts/descargar_datos.py --force       # vuelve a descargar
```

Alternativa manual: entra en
[**Releases**](https://github.com/Fabian1808/Analisis_Financiero_Integral_SEC/releases/latest),
descarga los `.zip` y extráelos dentro de `data/`.

### 3. Ejecutar el análisis

```bash
jupyter nbconvert --to notebook --execute --inplace Codigo/python.ipynb
```

O abre `Codigo/python.ipynb` en Jupyter / VS Code y ejecuta todas las celdas.

La primera ejecución tarda **~16 s** en construir `data/edgar.duckdb` (434 MB). Si el fichero ya
existe, se reutiliza y el cuaderno se recalcula en menos de un minuto.

### 4. Verificar integridad (sin descargar los datos)

```bash
pip install pytest ruff
ruff check scripts tests
pytest -q
```

Los tests validan que el notebook versionado esté ejecutado sin errores, que los 9 checksums del
release tengan formato y nombres esperados y que los scripts de descarga/compresión compilen.
El cuaderno original de exploración quedó archivado en `legacy/python_original.ipynb` como
referencia; no forma parte del flujo reproducible.

---

## Los datos

Los siete trimestres de la SEC se empaquetan en un asset por trimestre, más la base DuckDB y el
CSV de gastos:

| Asset | Contenido | Original | `.zip` |
|---|---|---:|---:|
| `sec-2025q1.zip` | SEC 2025Q1 (`sub`, `num`, `pre`, `tag`) | 614,4 MB | 121,8 MB |
| `sec-2025q2.zip` | SEC 2025Q2 | 584,7 MB | 75,3 MB |
| `sec-2025q3.zip` | SEC 2025Q3 | 620,6 MB | 121,9 MB |
| `sec-2025q4.zip` | SEC 2025Q4 | 644,6 MB | 62,8 MB |
| `sec-2026q1.zip` | SEC 2026Q1 | 640,5 MB | 81,3 MB |
| `sec-2026q2.zip` | SEC 2026Q2 | 685,0 MB | 57,6 MB |
| `sec-2026q3.zip` | SEC 2026Q3 | 940,3 MB | 62,1 MB |
| `edgar-duckdb.zip` | Base analítica `edgar.duckdb` | 413,8 MB | 164,1 MB |
| `data-csv.zip` | Dataset de gastos `data.csv` | 241,4 MB | 50,0 MB |
| **Total** | **7 trimestres + base + CSV** | **5.385 MB** | **797,0 MB** |

Cada `.zip` conserva la estructura de carpetas, de modo que extraerlo dentro de `data/` reproduce
exactamente el árbol que espera el cuaderno. Las huellas **SHA-256** de los nueve assets están en
[`CHECKSUMS.sha256`](CHECKSUMS.sha256) por si quieres verificar la integridad de la descarga.

### Estructura de los datos SEC

Cada trimestre contiene cuatro ficheros tabulados:

| Tabla | Contenido | Grano |
|---|---|---|
| `sub` | Presentaciones (quién, qué formulario, cuándo) | 1 fila por `adsh` |
| `num` | Hechos numéricos XBRL | 1 fila por hecho |
| `pre` | Líneas de los estados financieros | 1 fila por línea |
| `tag` | Diccionario de etiquetas | 1 fila por etiqueta + versión |

Trampas conceptuales que el cuaderno desactiva explícitamente:

- **`ddate`** es el cierre del periodo, no la fecha de presentación.
- **`qtrs`** es la *duración* del hecho (`0` saldo, `1` trimestre, `3` nueve meses, `4` año), no el
  número de trimestre.
- **`segments` / `coreg`** distinguen consolidado de desagregado; para comparar empresas hay que
  filtrar `segments = ''` y `coreg = ''`.
- No existe una única etiqueta de ingresos: conviven cuatro principales.

---

## Metodología

Cada decisión está justificada en el cuaderno y es reproducible.

| # | Decisión | Por qué |
|---|---|---|
| 1 | **DuckDB persistente** en lugar de cargar los `.txt` con pandas | 25,8 M de filas; una sola lectura de 16 s frente a minutos por sesión |
| 2 | **Deduplicación con `arg_max(...) FILTER (WHERE ... IS NOT NULL)`** | Evita que los comparativos de años posteriores sobrescriban datos completos |
| 3 | **Jerarquía de etiquetas de ingresos** | `RevenueFromContractWithCustomerExcludingAssessedTax` → `Revenues` → `...IncludingAssessedTax` → `SalesRevenueNet` |
| 4 | **Alineación por año fiscal** (`fy` + `ddate = period_date`) | El 16,1 % de las empresas no cierra en diciembre |
| 5 | **Q4 derivado** = FY − 9M | Los 10-Q no reportan Q4; agregarlo directamente produce un desplome falso |
| 6 | **Muestra emparejada** empresa contra sí misma | Sumar universos distintos confunde composición con crecimiento |
| 7 | **Denominadores no nulos** en los ratios | Un margen bruto solo tiene sentido sobre quien reporta coste de ventas |
| 8 | **Marca `is_reliable`** | Descarta errores de escala (`|NI| > 20 × activos`, `ingresos > 10 × activos`) |

Además se construyen indicadores de **sector** (divisiones SIC), **tecnología**
(SIC 3570–3579, 3661–3679, 3812, 7370–7379, 7389) y **energía**
(SIC 1311–1389, 2911, 4610–4619, 5171).

---

## Resultados

### Crecimiento FY2024 → FY2025 (muestra emparejada, 2.917 empresas)

| Métrica | Valor |
|---|---:|
| Ingresos 2024 | 16,46 billones USD |
| Ingresos 2025 | 17,36 billones USD |
| **Crecimiento agregado** | **+5,44 %** |
| Crecimiento mediano | +4,87 % |
| Empresas que crecen | 65,5 % |
| Beneficio 2024 | 1.383 mil M USD |
| Beneficio 2025 | 1.480 mil M USD |
| Crecimiento agregado del beneficio | +7,10 % |
| **Crecimiento mediano del beneficio** | **−6,10 %** |

La brecha entre el +7,1 % agregado y el −6,1 % mediano es el hallazgo central: **el crecimiento se
concentra en la cola grande de la distribución**.

### Crecimiento por sector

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

**Tecnología** crece **+13,77 %** frente a **+4,59 %** del resto: el triple.

### Panel trimestral balanceado (2.585 empresas, 6 trimestres)

| Trimestre | Ingresos (billones USD) | Variación QoQ |
|---|---:|---:|
| 2025Q1 | 3,76 | — |
| 2025Q2 | 3,95 | +5,00 % |
| 2025Q3 | 4,13 | +4,63 % |
| 2025Q4 | 4,21 | +1,92 % |
| 2026Q1 | 4,12 | −2,08 % |
| 2026Q2 | **4,55** | **+10,30 %** |

Crecimiento interanual: 2026Q1 **+9,64 %**, 2026Q2 **+15,17 %**.

**Descomposición de 2026Q2** — el incremento total es de 599,1 mil M USD:

| Grupo | Empresas | Interanual | Contribución |
|---|---:|---:|---:|
| Energía | 120 | **+46,66 %** | **28,9 %** (173,3 mil M) |
| Tecnología | 380 | +20,85 % | 13,4 % (80,6 mil M) |
| Resto | 2.085 | +10,82 % | 57,7 % |

Sin energía, el crecimiento cae a **+11,90 %**; sin energía ni tecnología, a **+10,82 %**.

### Rentabilidad (FY2025)

| Ratio | Valor |
|---|---:|
| Margen neto | 8,97 % |
| Margen operativo | 11,77 % |
| Margen bruto | 32,96 % |
| Conversión caja / beneficio | 1,49 |
| CAPEX / caja operativa | 0,38 |
| I+D / ingresos | 11,37 % |
| Tasa impositiva efectiva | 19,14 % |

Distribución del margen neto: p10 **−433,5 %**, p25 −34,1 %, **mediana +1,0 %**, p75 +10,6 %,
p90 **+24,3 %**. El **47,1 %** pierde dinero.

**El margen agregado (8,97 %) es ocho veces la mediana (1,0 %)**: el beneficio está
hiperconcentrado. El *top 10* se lleva el **30,8 %** del beneficio total y el **26,9 %** del
positivo. En ingresos, el *top 10* concentra el 18,3 %, el *top 50* el 41,0 % y el *top 100* el
53,5 %.

### Fragilidad financiera (4.998 empresas FY2025)

| Señal | Empresas | % |
|---|---:|---:|
| Pérdidas | 2.354 | **47,4 %** |
| Patrimonio negativo | 795 | **16,4 %** |
| Caja operativa negativa | 2.004 | **41,3 %** |
| Zona crítica (patrimonio y caja negativos) | **585** | — |

El patrimonio negativo no siempre es distress: AbbVie, Philip Morris, McDonald's o Starbucks lo
tienen por recompras y dividendos. La bandera debe leerse junto con la caja.

### Fiabilidad contable

| Prueba | Resultado |
|---|---|
| Líneas corruptas en `num` | 162 de 25,8 M (0,0006 %) |
| Valores vacíos | 4,5 % |
| Etiquetas propietarias | 13,2 % de media |
| Periodos reexpresados | 7,36 % |
| Cambios de etiqueta de ingresos | 75 empresas; crecimiento mediano 27 % vs 11 % |
| Ley de Benford (ingresos) | χ² = 4,27 · p = 0,83 (conforme) |
| Retraso mediano 10-Q / 10-K / 20-F | 38 / 65 / 112 días |
| Enmiendas | 2,0 % de las presentaciones |

---

## El segundo dataset: `data.csv`

`data/data.csv` es **independiente** del universo SEC: 1.000.000 de movimientos de gasto
(2023-01-01 → 2026-11-26, 25 columnas). Se audita con el mismo rigor.

**Lo que está bien:** sin nulos, sin duplicados, importes exactamente coherentes
(`cantidad × costo_unitario = monto_original`, `monto_original × tipo_cambio = monto_soles`),
fechas consistentes y una regla perfecta categoría → tipo de gasto.

**Lo que está mal:** el campo `presupuesto_mensual_soles` es **ruido aleatorio**
(r = −0,0015 con el gasto; varía fila a fila entre 25.000 y 900.000), el gasto no muestra
estacionalidad ni efecto fin de semana, los 150 proveedores están perfectamente atomizados
(HHI = 0,0067) y la urgencia o el estado no afectan al importe.

**Veredicto:** es un **dataset sintético**. No sirve para gestión presupuestaria; sí como ejercicio
de auditoría.

---

## Limitaciones

- **Cobertura de ingresos del ~71 %.** Bancos, SPAC y biotecnológicas pre-ingresos no siempre
  reportan una línea de ingresos consolidada; los agregados están sesgados hacia quien sí lo hace.
- **Sesgo de composición.** La muestra emparejada lo mitiga, no lo elimina.
- **Años fiscales no-diciembre (16,1 %).** El panel trimestral es exacto para cierres de diciembre;
  para el resto, la alineación por trimestre natural es aproximada.
- **Etiquetas propietarias (13,2 %).** No se mapean a conceptos estándar.
- **Cifras nominales en USD.** Sin ajuste por inflación ni tipo de cambio.
- **`data.csv` no es operativo.** Describe un generador sintético, no una empresa.

---

## Fuente y licencia

- **Datos SEC:** [Financial Statement Data Sets](https://www.sec.gov/dera/data/financial-statement-data-sets),
  documentos públicos del gobierno de EE. UU. (17 U.S.C. § 105).
- **Código:** [MIT](LICENSE).
- **Informe narrativo:** [`Informe_Exploracion_Datos.md`](Informe_Exploracion_Datos.md) — cómo
  empezó el análisis, qué se probó, qué falló y qué se descubrió.

> **La lección de fondo:** en datos financieros, la diferencia entre un análisis correcto y uno
> vistoso pero falso está en las decisiones de modelado —deduplicación, derivación de Q4, muestra
> emparejada, denominadores no nulos y control de escala—, no en los gráficos.
