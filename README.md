# Achleiten / Donau — уровень воды (км 2223.1)

Скрипт [`fetch_danube_level.py`](fetch_danube_level.py) собирает суточные уровни
воды на контрольном посту **Achleiten / Donau** из официальных источников,
объединяет их в одну очищенную таблицу и сохраняет в SQLite + CSV.

Пост:

| Параметр | Значение |
|---|---|
| Название | Achleiten |
| Река / км | Donau / 2223.1 |
| HZB-Nr (Австрия) | `207019` |
| DBMS-Nr | `10001019` |
| Danube FIS ID | `ATFRB00001G000122231` |
| PEGELONLINE UUID | `c389c9e2-a5d8-4104-a4cf-510ade44f143` |
| PEGELONLINE Nr | `10094006` |

## Быстрый запуск

Из корня проекта `timeseries` (где лежит `.venv`):

```bash
.venv/bin/python donau/fetch_danube_level.py \
    --db donau/achleiten.sqlite \
    --csv donau/achleiten_water_level.csv \
    --history-start 1990-01-01
```

Полезные опции:

```bash
--skip-recent        # только eHYD + локальный кэш, без оперативных источников
--rebuild            # не использовать накопленный кэш observations
--external-csv FILE  # CSV с официально предоставленными суточными значениями
-v                   # подробный лог
```

Результат:

* `achleiten.sqlite`
  * `observations` — накопительный кэш всех полученных значений
    (`station_id, date, source` — первичный ключ);
  * `water_level_daily` — итоговая таблица: одна строка на дату.
* `achleiten_water_level.csv` — та же итоговая таблица в CSV (UTF-8 BOM,
  удобно открывать в Excel);
* `achleiten.coverage.json` — отчёт о покрытии и найденных разрывах.

## Источники и их покрытие

| Источник | Что даёт | Покрытие на 2026-12-09 | Статус |
|---|---|---|---|
| **eHYD** (`ehyd.gv.at`) | официальные проверенные суточные средние, см | 1976-01-01 … 2023-12-31 | checked |
| **Hydrographischer Dienst OÖ** (`hydro.ooe.gv.at`) | суточные средние, скользящее окно | последние 365 дней | provisional |
| **PEGELONLINE / WSV** (`pegelonline.wsv.de`) | 15-мин сырые значения; скрипт сам считает суточное среднее | последние ~31 день | derived, raw |
| **Danube FIS Portal** (`danubeportal.com`) | мгновенные значения ~23:45, ~10 последних | последние ~10 дней | snapshot |
| **`--external-csv`** | данные, полученные официальным запросом | по вашему файлу | official request |

Приоритет при совпадении дат:
`eHYD` → `external-official` → `hydro.ooe` → `PEGELONLINE` (полное суточное
среднее) → `DanubeFIS` → `PEGELONLINE` (неполное суточное среднее).
Проверенный архив никогда не перезаписывается оперативными значениями.
Благодаря этому за «сегодня» в итоговую таблицу попадает актуальное
значение Danube FIS, а не частичное среднее за неполные сутки.

## Важно: разрыв 2024-01-01 … 2025-12-09

На момент проверки (2026-12-09) открытые официальные API не отдают
суточные значения за этот период:

* eHYD публикует только **проверенные** ряды; файл
  `W-Tagesmittel-207019.csv` имеет `Exportzeitraum [01.01.1976, 01.01.2024]`.
  У 782 из 798 OWF-постов eHYD `maxyear = 2023` — это общая задержка
  публикации «Hydrographisches Jahrbuch», а не ошибка поста.
* оперативные порталы хранят только короткое окно:
  * `hydro.ooe.gv.at` — ровно 365 дней;
  * `PEGELONLINE` — 31 день (в окне загрузки прямо написано
    «Es liegen nur Daten der letzten 31 Tage vor»);
  * `Danube FIS` — ~10 значений, публичного API истории нет;
  * HND Bayern (LfU) — 1 год, HTML без архива.

Поэтому скрипт **честно показывает разрыв** в `coverage.json`, а не
заполняет его выдуманными/интерполированными значениями.

### Как закрыть разрыв официально

1. **Запросить данные у оператора.** Achleiten обслуживает
   via donau — Österreichische Wasserstraßen-Gesellschaft mbH
   (в eHYD указана как Dienststelle/Messstellenbetreiber). Запросите
   суточные средние `W` за 2024–2025 в CSV и передайте файл скрипту:

   ```bash
   .venv/bin/python donau/fetch_danube_level.py \
       --external-csv official_achleiten_2024_2025.csv
   ```

   Формат: `date,water_level_cm` (ISO-даты; поддерживаются также
   `timestamp`/`value`, `;`, десятичная запятая).

2. **Дождаться публикации Jahrbuch** и просто перезапустить скрипт:
   eHYD-файл обновится, и проверенный ряд автоматически продлится.

3. **Запускать скрипт регулярно** (например, раз в сутки/неделю).
   Таблица `observations` накапливает данные, поэтому «хвост» больше
   не теряется и новые разрывы не появляются.

## Схема итоговой таблицы `water_level_daily`

| Колонка | Описание |
|---|---|
| `station_id` | `ATFRB00001G000122231` |
| `station_name`, `river`, `km`, `hzb_nr` | паспорт поста |
| `date` | местная календарная дата (`YYYY-MM-DD`, Europe/Vienna) |
| `timestamp_local` | ISO-8601 с offset Europe/Vienna |
| `timestamp_utc` | то же в UTC |
| `water_level_cm` | уровень воды, см над нулём поста (PNP 287.70 м) |
| `source` | `eHYD` / `hydro.ooe` / `PEGELONLINE` / `DanubeFIS` / `external-official` |
| `quality` | `checked_daily_mean`, `provisional_daily_mean_q140`, `derived_daily_mean_15min`, `instantaneous_snapshot`, … |
| `is_checked` | 1 — проверенные данные, 0 — оперативные/предварительные |
| `is_partial` | 1 — суточное среднее посчитано по неполным суткам (например, сегодня) |

## Использование из Python

```python
from pathlib import Path
from fetch_danube_level import load_daily_table

df = load_daily_table(Path("donau/achleiten.sqlite"))
print(df.tail())
```

`merge_sources()` также возвращает обычный `pandas.DataFrame`, поэтому
его легко передать в Polars: `pl.from_pandas(df)`.

## Лицензии и условия

* eHYD: данные Hydrographie Österreich; условия использования —
  https://ehyd.gv.at/ (разрешён только явно предлагаемый скачиваемый контент).
* Hydrographie OÖ / Land Oberösterreich: CC BY 4.0
  (набор данных https://www.data.gv.at/datasets/586e08a5-1ca6-400b-b2e2-dfd8fd3f429d).
* PEGELONLINE/WSV: DL-DE->Zero-2.0, необработанные (непроверенные) данные,
  https://www.pegelonline.wsv.de/gast/hilfe#hilfe_dwl_langfr_w_q.
* Danube FIS Portal: данные ICPDR / viaDonau, условия портала
  https://www.danubeportal.com/.

Скрипт не обходит авторизацию, не парсит защищённые страницы и не
использует агрегаторы вместо официальных источников.
