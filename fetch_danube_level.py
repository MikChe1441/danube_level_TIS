#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_danube_level.py
=====================

Сбор и объединение данных об уровне воды на контрольном посту
**Achleiten / Donau** (км 2223.1) в единую суточную таблицу.

Пост:
    * название:              Achleiten
    * река:                  Donau (Дунай)
    * километр:              2223.1
    * HZB-Nr (Австрия):      207019
    * DBMS-Nr:               10001019
    * Danube FIS station ID: ATFRB00001G000122231
    * PEGELONLINE UUID:      c389c9e2-a5d8-4104-a4cf-510ade44f143
    * PEGELONLINE Nr:        10094006
    * WISKI site/station:    OG / 207019

Что делает скрипт
------------------
1. Скачивает **проверенные исторические суточные средние** уровня воды
   (W-Tagesmittel, см) из официального австрийского портала eHYD.
   Файл eHYD по этому посту покрывает 1976-01-01 .. 2023-12-31.
2. Закрывает «свежий хвост» ряда данными официальных оперативных сервисов:
       * Hydrographischer Dienst Oberösterreich (hydro.ooe.gv.at) —
         скользящее окно 365 дней суточных средних;
       * PEGELONLINE (WSV, Германия; источник данных для этого поста —
         viaDonau) — 15-минутные сырые значения за последние ~31 день,
         из которых скрипт сам считает суточное среднее;
       * Danube FIS Portal (ICPDR / viaDonau) — последние ~10 суточных
         мгновенных значений (около 23:45 местного времени).
3. Явно проверяет и печатает **разрывы покрытия**. Между проверенным
   архивом eHYD (конец 2023) и оперативными окнами (последний год)
   остаётся исторический разрыв 2024-01-01 .. ~(сегодня - 365 дней).
   Этот разрыв нельзя закрыть без авторизации/ручного запроса к
   оператору: см. подробное объяснение в блоке «ВАЖНОЕ ОГРАНИЧЕНИЕ»
   ниже. Скрипт не подменяет официальные данные суррогатом.
4. Сохраняет результат в SQLite (таблица `water_level_daily`) и CSV,
   а также ведёт локальный накопительный кэш `observations`, чтобы
   при повторных запусках не терять уже полученные оперативные данные.

ВАЖНОЕ ОГРАНИЧЕНИЕ (GAP) И ПОЧЕМУ ОН ЕСТЬ
-----------------------------------------
* eHYD отдаёт только **проверенные** суточные ряды. На 2026-12-09
  файл W-Tagesmittel-207019.csv имеет `Exportzeitraum
  [01.01.1976 00:00, 01.01.2024 00:00]`, т.е. последний день —
  2023-12-31. Это общая ситуация для всех постов eHYD: метаданные
  `Messstellen/json?filter=owf` показывают `maxyear = 2023` у 782 из
  798 постов. Причина — публикация только после выхода
  «Hydrographisches Jahrbuch» (проверка и контроль качества).
* Оперативные официальные порталы хранят только короткое окно:
      - hydro.ooe.gv.at: ровно 365 дней (проверено: `S/year.json`
        начинается за 365 дней до текущей даты);
      - PEGELONLINE: 31 день сырых 15-минутных значений для этого
        поста (модальное окно загрузки: min = сегодня-31 день);
      - Danube FIS: ~10 последних суточных значений на странице
        `waterLevel/details/...` (публичного API истории нет);
      - HND Bayern (LfU): 1 год, HTML-таблица, тоже без архива.
* Итог: 2024-01-01 .. (сегодня - 365 дней) недоступен ни из одного
  найденного открытого официального API без сессии/ручного запроса.
  Скрипт это честно фиксирует в отчёте о покрытии.
* Реализованный «запасной путь»:
      1) приоритетный источник для последнего года — официальный
         Hydrographischer Dienst Oberösterreich (не агрегатор);
      2) перекрёстная проверка/заполнение — PEGELONLINE (WSV) и
         Danube FIS (ICPDR/viaDonau);
      3) локальный кэш `observations` в SQLite: каждый запуск
         добавляет новые сутки, поэтому «хвост» не теряется и
         будущие разрывы автоматически не возникают. Исторический
         разрыв 2024–2025 при этом не «выдумывается» — он остаётся
         видимым в отчёте, пока оператор не опубликует проверенные
         данные или не будет оформлен официальный запрос.

Официальные страницы и наборы данных (все URL — в коде ниже)
-------------------------------------------------------------
eHYD:
  * портал:                 https://ehyd.gv.at/
  * список постов (OWF):    https://ehyd.gv.at/services/Messstellen/json?filter=owf
  * инфо о посте:           https://ehyd.gv.at/services/Messstellen/info?hzbnr=207019
  * список файлов поста:    поле `fjson` в ответе Messstellen/json
  * файл суточных средних:  https://ehyd.gv.at/services/MessstellenExtraData/owf?id=207019&file=2
  * описание eHYD:          https://www.bmluk.gv.at/themen/wasser/wasser-oesterreich/hydrographie/der-weg-zu-den-daten.html
  * цифровой ежегодник:     https://wasser.gv.at/hydjb/  (только 2014–2023)

Hydrographischer Dienst Oberösterreich:
  * портал:                 https://hydro.ooe.gv.at/
  * конфиг приложения:      https://hydro.ooe.gv.at/config/app.json  (dataPath = ./daten)
  * список постов:          https://hydro.ooe.gv.at/daten/internet/stations/stations.json
  * карточка поста:         https://hydro.ooe.gv.at/daten/internet/stations/OG/207019/index.json
  * суточные средние (1Y):  https://hydro.ooe.gv.at/daten/internet/stations/OG/207019/S/year.json
  * открытые данные OÖ:     https://www.data.gv.at/datasets/586e08a5-1ca6-400b-b2e2-dfd8fd3f429d
  * ZRXP-экспорт (2 суток):  https://data.ooe.gv.at/files/hydro/HDOOE_Export_OG.zrxp

PEGELONLINE (WSV, Германия):
  * портал:                 https://www.pegelonline.wsv.de/
  * карточка поста:         https://www.pegelonline.wsv.de/gast/stammdaten?pegelnr=10094006
  * REST-API поста:         https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations/c389c9e2-a5d8-4104-a4cf-510ade44f143.json
  * измерения W:            https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations/c389c9e2-a5d8-4104-a4cf-510ade44f143/W/measurements.json?start=P30D
  * справка/лицензия:       https://www.pegelonline.wsv.de/gast/hilfe#hilfe_dwl_langfr_w_q
                            (DL-DE->Zero-2.0, необработанные данные)

Danube FIS Portal:
  * портал:                 https://www.danubeportal.com/
  * список уровней:         https://www.danubeportal.com/waterLevel
  * карточка поста:         https://www.danubeportal.com/waterLevel/details/ATFRB00001G000122231
  * данные на странице:     JS-переменная `var measure = [...]` (последние ~10 значений)

Запуск
------
    python3 fetch_danube_level.py \
        --db achleiten.sqlite \
        --csv achleiten_water_level.csv \
        --history-start 1990-01-01

Зависимости: requests, pandas (pandas уже есть в проектном .venv).
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sqlite3
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ---------------------------------------------------------------------------
# 1. Конфигурация поста и источников
# ---------------------------------------------------------------------------

LOCAL_TZ = "Europe/Vienna"          # все исходные данные — местное время Австрии
UTC = timezone.utc

EHYD_BASE = "https://ehyd.gv.at/services"
EHYD_MESSSTELLEN = f"{EHYD_BASE}/Messstellen/json"
EHYD_EXTRA_DATA = f"{EHYD_BASE}/MessstellenExtraData"
EHYD_STATION_INFO = f"{EHYD_BASE}/Messstellen/info"
EHYD_PEGEL_AKTUELL = f"{EHYD_BASE}/PegelAktuell/json"

OOE_BASE = "https://hydro.ooe.gv.at/daten/internet"
OOE_STATIONS = f"{OOE_BASE}/stations/stations.json"
OOE_STATION_INDEX = f"{OOE_BASE}/stations/OG/207019/index.json"
OOE_YEAR_JSON = f"{OOE_BASE}/stations/OG/207019/S/year.json"

PEGELONLINE_STATION = (
    "https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations/"
    "c389c9e2-a5d8-4104-a4cf-510ade44f143.json"
)
PEGELONLINE_W = (
    "https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations/"
    "c389c9e2-a5d8-4104-a4cf-510ade44f143/W/measurements.json"
)

DANUBE_FIS_DETAILS = (
    "https://www.danubeportal.com/waterLevel/details/ATFRB00001G000122231"
)

# Приоритет источников при совпадении дат.
# Чем меньше число — тем «официальнее»/предпочтительнее значение.
SOURCE_PRIORITY = {
    "eHYD": 10,             # проверенные суточные средние (архив)
    "external-official": 15,  # данные, полученные официальным запросом (CSV вручную)
    "hydro.ooe": 20,        # официальные суточные средние, но предварительные
    "PEGELONLINE": 30,      # наш расчёт суточного среднего из 15-мин сырых данных
    "DanubeFIS": 32,        # мгновенное значение; используется для «сегодня»,
                            # если нет полного суточного среднего
}

# Человекочитаемые названия и флаги качества
SOURCE_LABEL = {
    "eHYD": "eHYD (BMLUK/Hydrographie Österreich), checked daily mean",
    "external-official": "Official data supplied on request (CSV import)",
    "hydro.ooe": "Hydrographischer Dienst Oberösterreich, provisional daily mean",
    "PEGELONLINE": "PEGELONLINE/WSV, derived daily mean from 15-min raw data",
    "DanubeFIS": "Danube FIS Portal (ICPDR/viaDonau), instantaneous ~23:45",
}

REQUEST_TIMEOUT = (15, 90)  # (connect, read), секунды


@dataclass(frozen=True)
class Station:
    name: str = "Achleiten"
    river: str = "Donau"
    km: float = 2223.1
    hzb_nr: str = "207019"
    dbms_nr: str = "10001019"
    danube_fis_id: str = "ATFRB00001G000122231"
    pegelonline_uuid: str = "c389c9e2-a5d8-4104-a4cf-510ade44f143"
    pegelonline_nr: str = "10094006"
    ooe_site: str = "OG"


STATION = Station()


# ---------------------------------------------------------------------------
# 2. HTTP-слой: requests.Session, ретраи, таймауты, заголовки
# ---------------------------------------------------------------------------

class SourceError(RuntimeError):
    """Ошибка получения/разбора данных официального источника."""


def build_session() -> requests.Session:
    """
    Сессия requests с:
      * ретраями на временные ошибки (429/5xx, обрывы соединения);
      * таймаутами (задаются в _request);
      * реалистичными заголовками (некоторые порталы отдают 406/403 без UA);
      * Referer для eHYD — сервисы исторически проверяют его наличие.
    """
    session = requests.Session()
    retry = Retry(
        total=5,
        connect=5,
        read=5,
        backoff_factor=1.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET", "POST"}),
        respect_retry_after_header=True,
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=10)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 "
                "danube-level-research-script/1.0"
            ),
            "Accept": "application/json,text/plain,*/*",
            "Accept-Language": "de-AT,de;q=0.9,en;q=0.8",
            "Referer": "https://ehyd.gv.at/",
        }
    )
    return session


def _request(
    session: requests.Session,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    timeout: tuple[int, int] = REQUEST_TIMEOUT,
) -> requests.Response:
    """GET с проверкой статуса и понятной ошибкой."""
    try:
        response = session.get(url, params=params, timeout=timeout)
    except requests.RequestException as exc:
        raise SourceError(f"HTTP error for {url}: {exc}") from exc
    if response.status_code != 200:
        raise SourceError(
            f"HTTP {response.status_code} for {url} "
            f"(content-type={response.headers.get('Content-Type')})"
        )
    return response


def get_json(session: requests.Session, url: str, **kwargs: Any) -> Any:
    response = _request(session, url, **kwargs)
    try:
        return response.json()
    except ValueError as exc:
        raise SourceError(f"Invalid JSON from {url}: {exc}") from exc


def get_text(session: requests.Session, url: str, **kwargs: Any) -> str:
    response = _request(session, url, **kwargs)
    # eHYD CSV/страницы отдают ISO-8859-1 (cp1252); requests угадывает не всегда.
    encoding = response.encoding or "iso-8859-1"
    if encoding.lower() in {"iso-8859-1", "latin-1"}:
        encoding = "cp1252"
    return response.content.decode(encoding, errors="replace")


# ---------------------------------------------------------------------------
# 3. eHYD — проверенный исторический архив (1976 .. 2023)
# ---------------------------------------------------------------------------

def ehyd_find_station(session: requests.Session) -> dict[str, Any]:
    """
    Находит пост 207019 в официальном списке OWF-постов eHYD.

    Endpoint: https://ehyd.gv.at/services/Messstellen/json?filter=owf
    В properties каждого feature лежит поле `fjson` — JSON-строка со
    списком доступных файлов (Stammdaten, W-Tagesmittel, Q-Tagesmittel, ...).
    """
    data = get_json(session, EHYD_MESSSTELLEN, params={"filter": "owf"})
    for feature in data.get("features", []):
        props = feature.get("properties", {})
        if str(props.get("hzbnr01")) == STATION.hzb_nr:
            return props
    raise SourceError(
        f"Station HZB {STATION.hzb_nr} not found in eHYD Messstellen/json?filter=owf"
    )


def ehyd_file_list(props: dict[str, Any]) -> list[dict[str, Any]]:
    raw = props.get("fjson")
    if not raw:
        return []
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SourceError(f"Cannot parse eHYD fjson: {exc}") from exc


def ehyd_daily_file_entry(props: dict[str, Any]) -> dict[str, Any]:
    """Возвращает запись файла W-Tagesmittel (суточные средние уровня)."""
    for entry in ehyd_file_list(props):
        if entry.get("ftyp") == "owf_wasserst_tagesmittel":
            return entry
    raise SourceError("eHYD: W-Tagesmittel file not listed for this station")


def ehyd_download_daily(
    session: requests.Session, file_entry: dict[str, Any]
) -> tuple[pd.DataFrame, dict[str, str]]:
    """
    Скачивает и разбирает eHYD W-Tagesmittel.

    URL: https://ehyd.gv.at/services/MessstellenExtraData/owf?id=207019&file=2
    (в UI поле msttyp = "owf"; номер файла — fjson[*].filenr).

    Формат (cp1252, CRLF, ';'):
        Messstelle: ;Achleiten
        ...
        Einheit: ;[cm]
        Exportzeitraum: ;[01.01.1976 00:00,01.01.2024 00:00]
        Werte:
        01.01.1976 00:00:00;   255
        ...
        01.01.2024 00:00:00; Lücke     <- «Lücke» = пропуск

    Возвращает DataFrame [date, water_level_cm] и словарь заголовков.
    """
    url = f"{EHYD_EXTRA_DATA}/owf"
    text = get_text(session, url, params={"id": STATION.hzb_nr, "file": file_entry["filenr"]})

    headers: dict[str, str] = {}
    values_started = False
    rows: list[tuple[str, float | None]] = []
    row_re = re.compile(r"^(\d{2}\.\d{2}\.\d{4}) (\d{2}:\d{2}:\d{2});\s*(.*)$")

    for line in text.splitlines():
        line = line.strip("\ufeff\r\n ")
        if not values_started:
            if line.lower().startswith("werte:"):
                values_started = True
                continue
            if ";" in line:
                key, _, value = line.partition(";")
                headers[key.strip().rstrip(":")] = value.strip()
            continue

        if not line:
            continue
        match = row_re.match(line)
        if not match:
            continue
        day, clock, raw_value = match.groups()
        raw_value = raw_value.strip().replace(",", ".")
        try:
            value = float(raw_value)
        except ValueError:
            value = None  # "Lücke", "---", пусто
        rows.append((f"{day} {clock}", value))

    if not rows:
        raise SourceError("eHYD: no values parsed from W-Tagesmittel file")

    frame = pd.DataFrame(rows, columns=["timestamp_local", "water_level_cm"])
    frame["timestamp_local"] = pd.to_datetime(
        frame["timestamp_local"], format="%d.%m.%Y %H:%M:%S", errors="coerce"
    )
    frame = frame.dropna(subset=["timestamp_local"]).copy()
    frame["date"] = frame["timestamp_local"].dt.date
    frame["water_level_cm"] = pd.to_numeric(frame["water_level_cm"], errors="coerce")
    frame["source"] = "eHYD"
    frame["quality"] = "checked_daily_mean"
    frame["is_checked"] = 1
    frame["is_partial"] = 0
    return frame, headers


# ---------------------------------------------------------------------------
# 4. Hydrographischer Dienst Oberösterreich — последние 365 дней
# ---------------------------------------------------------------------------

def ooe_station_card(session: requests.Session) -> dict[str, Any]:
    """Карточка поста: проверяем, что это действительно Achleiten/Donau."""
    data = get_json(session, OOE_STATION_INDEX)
    if str(data.get("station_no")) != STATION.hzb_nr:
        raise SourceError(
            f"hydro.ooe station mismatch: {data.get('station_no')} != {STATION.hzb_nr}"
        )
    if data.get("station_name") != STATION.name:
        logging.warning(
            "hydro.ooe station name is %r, expected %r",
            data.get("station_name"),
            STATION.name,
        )
    return data


def ooe_fetch_daily(session: requests.Session) -> pd.DataFrame:
    """
    Суточные средние уровня воды за скользящие 365 дней.

    Endpoint: https://hydro.ooe.gv.at/daten/internet/stations/OG/207019/S/year.json

    Ответ — список блоков; нужный блок:
        parametertype_name = "W"
        ts_name = "20 - Tagesmittel"
        ts_unitname = "centimeter"
        data = [[ISO timestamp with offset, value, accuracy, quality_code], ...]

    ВАЖНО: параметр `period_alias` в API ограничен значениями 7D/8D/1M/1Y;
    произвольный исторический диапазон (2024–2025) этим API не отдаётся.
    За это отвечает только проверенный архив eHYD (см. выше).
    """
    payload = get_json(session, OOE_YEAR_JSON)
    blocks = payload if isinstance(payload, list) else [payload]
    selected: dict[str, Any] | None = None
    for block in blocks:
        if not isinstance(block, dict):
            continue
        if block.get("parametertype_name") != "W":
            continue
        if "Tagesmittel" not in str(block.get("ts_name", "")):
            continue
        selected = block
        break
    if selected is None:
        raise SourceError("hydro.ooe: W Tagesmittel block not found in S/year.json")
    unit = str(selected.get("ts_unitname", "")).lower()
    if "centimeter" not in unit and "cm" not in unit:
        raise SourceError(f"hydro.ooe: unexpected unit {selected.get('ts_unitname')!r}, expected cm")

    rows = selected.get("data") or []
    if not rows:
        raise SourceError("hydro.ooe: empty data array")

    frame = pd.DataFrame(
        [
            {
                "timestamp_local": row[0],
                "water_level_cm": pd.to_numeric(row[1], errors="coerce"),
                "accuracy_pct": row[2] if len(row) > 2 else None,
                "quality_code": row[3] if len(row) > 3 else None,
            }
            for row in rows
            if isinstance(row, (list, tuple)) and len(row) >= 2
        ]
    )
    if frame.empty:
        raise SourceError("hydro.ooe: no usable rows")

    # В исходнике timestamp уже содержит смещение (+01:00/+02:00).
    frame["timestamp_local"] = pd.to_datetime(
        frame["timestamp_local"], utc=True, errors="coerce"
    ).dt.tz_convert(LOCAL_TZ)
    frame = frame.dropna(subset=["timestamp_local"]).copy()
    frame["date"] = frame["timestamp_local"].dt.date
    frame["source"] = "hydro.ooe"
    frame["quality"] = frame["quality_code"].map(
        lambda code: f"provisional_daily_mean_q{int(code)}" if pd.notna(code) else "provisional_daily_mean"
    )
    frame["is_checked"] = 0
    frame["is_partial"] = 0
    return frame[
        ["date", "timestamp_local", "water_level_cm", "source", "quality", "is_checked", "is_partial"]
    ]


# ---------------------------------------------------------------------------
# 5. PEGELONLINE (WSV) — 15-минутные сырые данные за ~31 день
# ---------------------------------------------------------------------------

def pegelonline_check_station(session: requests.Session) -> dict[str, Any]:
    data = get_json(session, PEGELONLINE_STATION)
    if data.get("uuid") != STATION.pegelonline_uuid:
        raise SourceError("PEGELONLINE station UUID mismatch")
    if data.get("shortname", "").upper() != STATION.name.upper():
        raise SourceError(f"PEGELONLINE station name mismatch: {data.get('shortname')}")
    if abs(float(data.get("km", 0)) - STATION.km) > 0.2:
        logging.warning("PEGELONLINE km=%s differs from %.1f", data.get("km"), STATION.km)
    return data


def pegelonline_fetch_recent(session: requests.Session, days: int = 30) -> pd.DataFrame:
    """
    Сырые 15-минутные значения уровня (см) за последние `days` дней.

    Endpoint:
      https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations/<uuid>/W/measurements.json?start=P30D

    API отдаёт только последние 31 день (окно загрузки PEGELONLINE:
    min = сегодня-31 день). Исторический архив для *этого* поста
    недоступен: в модальном окне загрузки стоит пометка
    «Es liegen nur Daten der letzten 31 Tage vor».

    Мы сами считаем суточное среднее по местным календарным суткам
    и помечаем его как derived: это не официальное «Tagesmittel».
    """
    data = get_json(session, PEGELONLINE_W, params={"start": f"P{days}D"})
    if not isinstance(data, list) or not data:
        raise SourceError("PEGELONLINE: empty measurements")

    frame = pd.DataFrame(data)
    frame["timestamp_local"] = pd.to_datetime(
        frame["timestamp"], utc=True, errors="coerce"
    ).dt.tz_convert(LOCAL_TZ)
    frame["water_level_cm"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame.dropna(subset=["timestamp_local", "water_level_cm"])

    # Группировка по местной дате; считаем count/min/max для контроля полноты суток.
    grouped = (
        frame.groupby(frame["timestamp_local"].dt.date)
        .agg(
            water_level_cm=("water_level_cm", "mean"),
            n_values=("water_level_cm", "size"),
            first_ts=("timestamp_local", "min"),
            last_ts=("timestamp_local", "max"),
        )
        .reset_index()
        .rename(columns={"timestamp_local": "date"})
    )
    grouped["date"] = pd.to_datetime(grouped["date"]).dt.date
    # Полные сутки = 96 четвертьчасовых значений (в дни перехода на летнее
    # время — 92/100; не считаем это ошибкой, только помечаем).
    grouped["quality"] = grouped["n_values"].map(
        lambda n: "derived_daily_mean_15min" if n >= 92 else f"derived_daily_mean_partial_n{int(n)}"
    )
    grouped["source"] = "PEGELONLINE"
    grouped["is_checked"] = 0
    grouped["is_partial"] = (grouped["n_values"] < 92).astype(int)
    grouped["timestamp_local"] = pd.to_datetime(grouped["date"]).dt.tz_localize(
        LOCAL_TZ, ambiguous="NaT", nonexistent="shift_forward"
    )
    return grouped[
        ["date", "timestamp_local", "water_level_cm", "source", "quality", "is_checked", "is_partial"]
    ]


# ---------------------------------------------------------------------------
# 6. Danube FIS Portal — последние ~10 суточных значений
# ---------------------------------------------------------------------------

def danube_fis_fetch_recent(session: requests.Session) -> pd.DataFrame:
    """
    Парсит серверно-рендеренную карточку поста Danube FIS.

    Публичного JSON/API истории у портала нет (CodeIgniter, данные
    вставляются в HTML). На странице есть JS-переменная:

        var measure = [{"measure_date":"2026-12-09 11:15:00","value":"245"},
                       {"measure_date":"2026-12-08 23:45:00","value":"246"}, ...];

    Это НЕ суточные средние, а мгновенные значения (обычно раз в сутки
    около 23:45 + текущее). Используем только как последний fallback.

    Endpoint:
      https://www.danubeportal.com/waterLevel/details/ATFRB00001G000122231
    """
    html = get_text(session, DANUBE_FIS_DETAILS)
    match = re.search(r"var\s+measure\s*=\s*(\[.*?\])\s*;", html, flags=re.S)
    if not match:
        raise SourceError("Danube FIS: `var measure = [...]` not found")

    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise SourceError(f"Danube FIS: invalid measure JSON: {exc}") from exc

    rows: list[dict[str, Any]] = []
    for item in payload:
        try:
            ts = pd.Timestamp(item["measure_date"])
            value = float(str(item["value"]).replace(",", "."))
        except (KeyError, TypeError, ValueError):
            continue
        if ts.tzinfo is None:
            ts = ts.tz_localize(LOCAL_TZ, ambiguous="NaT", nonexistent="shift_forward")
        rows.append({"timestamp_local": ts, "water_level_cm": value})

    if not rows:
        raise SourceError("Danube FIS: no usable measurements")

    frame = pd.DataFrame(rows)
    frame["date"] = frame["timestamp_local"].dt.date
    frame["source"] = "DanubeFIS"
    frame["quality"] = "instantaneous_snapshot"
    frame["is_checked"] = 0
    frame["is_partial"] = 0
    return frame[
        ["date", "timestamp_local", "water_level_cm", "source", "quality", "is_checked", "is_partial"]
    ]


# ---------------------------------------------------------------------------
# 7. Слияние, отчёт о покрытии, SQLite
# ---------------------------------------------------------------------------

def normalize_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Приводит любой источник к единой схеме и типам."""
    out = frame.copy()
    out["date"] = pd.to_datetime(out["date"]).dt.date
    out["water_level_cm"] = pd.to_numeric(out["water_level_cm"], errors="coerce")
    out = out.dropna(subset=["date", "water_level_cm"])

    if "is_partial" not in out.columns:
        out["is_partial"] = 0
    out["is_partial"] = out["is_partial"].fillna(0).astype(int)

    # Неполное суточное среднее (например, «сегодня» по PEGELONLINE)
    # всегда хуже полного значения и хуже официального snapshot Danube FIS.
    out["source_priority"] = (
        out["source"].map(SOURCE_PRIORITY).fillna(999).astype(int) + out["is_partial"] * 10
    )

    # eHYD отдаёт наивные метки (местное время без offset); остальные
    # источники — tz-aware. Приводим всё к Europe/Vienna, затем к UTC.
    ts = pd.to_datetime(out["timestamp_local"], errors="coerce")
    if ts.dt.tz is None:
        ts = ts.dt.tz_localize(LOCAL_TZ, ambiguous="NaT", nonexistent="shift_forward")
    else:
        ts = ts.dt.tz_convert(LOCAL_TZ)
    out["timestamp_local"] = ts
    out["timestamp_utc"] = ts.dt.tz_convert(UTC)
    return out


def merge_sources(frames: Iterable[pd.DataFrame], history_start: date) -> pd.DataFrame:
    """
    Объединяет источники по календарной дате.

    Правило: для одной даты выбирается строка с минимальным
    source_priority (eHYD > hydro.ooe > PEGELONLINE > DanubeFIS).
    Так проверенный архив никогда не перезаписывается оперативными
    значениями, а при отсутствии eHYD используется лучший официальный
    оперативный источник.
    """
    parts = [normalize_frame(f) for f in frames if f is not None and not f.empty]
    if not parts:
        raise SourceError("No data collected from any source")

    merged = pd.concat(parts, ignore_index=True)
    merged = merged[merged["date"] >= history_start].copy()
    merged = merged.sort_values(["date", "source_priority"])
    merged = merged.drop_duplicates(subset=["date"], keep="first")
    merged = merged.sort_values("date").reset_index(drop=True)
    return merged


def coverage_report(merged: pd.DataFrame, history_start: date, history_end: date) -> dict[str, Any]:
    """Считает непрерывные интервалы отсутствующих дат и покрытие по источникам."""
    expected = pd.date_range(history_start, history_end, freq="D").date
    present = set(merged["date"])
    missing = [d for d in expected if d not in present]

    gaps: list[dict[str, Any]] = []
    if missing:
        start = prev = missing[0]
        for day in missing[1:]:
            if day == prev + timedelta(days=1):
                prev = day
                continue
            gaps.append(
                {
                    "start": start.isoformat(),
                    "end": prev.isoformat(),
                    "days": (prev - start).days + 1,
                }
            )
            start = prev = day
        gaps.append(
            {
                "start": start.isoformat(),
                "end": prev.isoformat(),
                "days": (prev - start).days + 1,
            }
        )

    by_source = (
        merged.groupby("source")
        .agg(first_date=("date", "min"), last_date=("date", "max"), rows=("date", "size"))
        .reset_index()
    )
    by_source["first_date"] = by_source["first_date"].astype(str)
    by_source["last_date"] = by_source["last_date"].astype(str)

    return {
        "requested_start": history_start.isoformat(),
        "requested_end": history_end.isoformat(),
        "rows_present": int(len(merged)),
        "rows_expected": int(len(expected)),
        "missing_days_total": int(len(missing)),
        "gaps": gaps,
        "sources": by_source.to_dict(orient="records"),
    }


# --- SQLite ---------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    station_id       TEXT NOT NULL,
    date             TEXT NOT NULL,          -- ISO YYYY-MM-DD (местная дата)
    timestamp_local  TEXT NOT NULL,          -- ISO 8601 с offset Europe/Vienna
    timestamp_utc    TEXT NOT NULL,
    water_level_cm   REAL NOT NULL,
    source           TEXT NOT NULL,
    quality          TEXT NOT NULL,
    is_checked       INTEGER NOT NULL DEFAULT 0,
    is_partial       INTEGER NOT NULL DEFAULT 0,
    fetched_at       TEXT NOT NULL,
    PRIMARY KEY (station_id, date, source)
);

CREATE INDEX IF NOT EXISTS idx_observations_date
    ON observations (station_id, date);

CREATE TABLE IF NOT EXISTS water_level_daily (
    station_id       TEXT NOT NULL,
    station_name     TEXT NOT NULL,
    river            TEXT NOT NULL,
    km               REAL NOT NULL,
    hzb_nr           TEXT NOT NULL,
    danube_fis_id    TEXT NOT NULL,
    date             TEXT NOT NULL,
    timestamp_local  TEXT NOT NULL,
    timestamp_utc    TEXT NOT NULL,
    water_level_cm   REAL NOT NULL,
    source           TEXT NOT NULL,
    quality          TEXT NOT NULL,
    is_checked       INTEGER NOT NULL,
    is_partial       INTEGER NOT NULL,
    PRIMARY KEY (station_id, date)
);
"""


def save_observations(db_path: Path, frame: pd.DataFrame) -> None:
    """
    Накопительный кэш: вставляем/обновляем строки по (station, date, source).
    Это позволяет повторным запускам не терять уже собранные оперативные
    данные и постепенно «залечивать» хвост ряда.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    fetched_at = datetime.now(UTC).isoformat(timespec="seconds")

    records = [
        (
            STATION.danube_fis_id,
            row.date.isoformat(),
            pd.Timestamp(row.timestamp_local).isoformat(),
            pd.Timestamp(row.timestamp_utc).isoformat(),
            float(row.water_level_cm),
            str(row.source),
            str(row.quality),
            int(row.is_checked),
            int(getattr(row, "is_partial", 0)),
            fetched_at,
        )
        for row in frame.itertuples(index=False)
    ]

    with sqlite3.connect(db_path) as con:
        con.executescript(SCHEMA)
        con.executemany(
            """
            INSERT INTO observations
                (station_id, date, timestamp_local, timestamp_utc,
                 water_level_cm, source, quality, is_checked, is_partial, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(station_id, date, source) DO UPDATE SET
                timestamp_local = excluded.timestamp_local,
                timestamp_utc   = excluded.timestamp_utc,
                water_level_cm  = excluded.water_level_cm,
                quality         = excluded.quality,
                is_checked      = excluded.is_checked,
                is_partial      = excluded.is_partial,
                fetched_at      = excluded.fetched_at
            """,
            records,
        )
        con.commit()


def load_observations(db_path: Path) -> pd.DataFrame:
    """Читает весь накопленный кэш из SQLite."""
    with sqlite3.connect(db_path) as con:
        return pd.read_sql_query(
            "SELECT * FROM observations WHERE station_id = ?",
            con,
            params=(STATION.danube_fis_id,),
        )


def save_daily_table(db_path: Path, merged: pd.DataFrame, history_end: date) -> None:
    """Перезаписывает итоговую дневную таблицу (одна строка на дату)."""
    out = merged.copy()
    out["station_id"] = STATION.danube_fis_id
    out["station_name"] = STATION.name
    out["river"] = STATION.river
    out["km"] = STATION.km
    out["hzb_nr"] = STATION.hzb_nr
    out["danube_fis_id"] = STATION.danube_fis_id
    out["date"] = out["date"].astype(str)
    out["timestamp_local"] = _iso_local(out["timestamp_local"])
    out["timestamp_utc"] = pd.to_datetime(out["timestamp_utc"], utc=True).map(
        lambda x: x.isoformat() if pd.notna(x) else ""
    )
    out["is_checked"] = out["is_checked"].astype(int)
    out["is_partial"] = out["is_partial"].astype(int)
    out = out[
        [
            "station_id",
            "station_name",
            "river",
            "km",
            "hzb_nr",
            "danube_fis_id",
            "date",
            "timestamp_local",
            "timestamp_utc",
            "water_level_cm",
            "source",
            "quality",
            "is_checked",
            "is_partial",
        ]
    ]

    with sqlite3.connect(db_path) as con:
        con.executescript(SCHEMA)
        con.execute("DELETE FROM water_level_daily WHERE station_id = ?", (STATION.danube_fis_id,))
        out.to_sql("water_level_daily", con, if_exists="append", index=False)
        con.commit()


def _iso_local(series: pd.Series) -> pd.Series:
    """Безопасно приводит смешанные tz-aware значения к ISO-8601 в Europe/Vienna."""
    return (
        pd.to_datetime(series, utc=True, errors="coerce")
        .dt.tz_convert(LOCAL_TZ)
        .map(lambda x: x.isoformat() if pd.notna(x) else "")
    )


def load_external_official_csv(path: Path) -> pd.DataFrame:
    """
    Запасной путь для закрытия «архивного» разрыва 2024–2025.

    Если оператор (viaDonau / BMLUK / Hydrographie Österreich) по
    официальному запросу предоставил суточные значения, их можно
    положить в CSV и передать скрипту:

        date,water_level_cm
        2024-01-01,312
        ...

    Поддерживаются также колонки `timestamp`, `value`,
    разделитель `;`/`,` и десятичная запятая. Источник помечается как
    `external-official` и имеет приоритет выше оперативных, но ниже
    проверенного eHYD — так архивные данные не перезаписываются.
    """
    frame = pd.read_csv(path, sep=None, engine="python")
    frame.columns = [str(c).strip().lower() for c in frame.columns]

    ts_col = next((c for c in ("date", "timestamp", "timestamp_local", "datetime") if c in frame.columns), None)
    value_col = next((c for c in ("water_level_cm", "value", "wert", "waterlevel") if c in frame.columns), None)
    if ts_col is None or value_col is None:
        raise SourceError(
            f"external CSV must contain date/timestamp and water_level_cm/value columns; got {list(frame.columns)}"
        )

    values = frame[value_col]
    if not pd.api.types.is_numeric_dtype(values):
        values = values.astype(str).str.replace(",", ".", regex=False)

    # ISO-даты нельзя парсить с dayfirst=True (pandas 3 иначе меняет месяц/день).
    raw_ts = frame[ts_col].astype(str).str.strip()
    is_iso = raw_ts.str.match(r"^\d{4}-\d{2}-\d{2}")
    parsed_ts = pd.Series(pd.NaT, index=frame.index, dtype="datetime64[ns]")
    if is_iso.any():
        parsed_ts.loc[is_iso] = pd.to_datetime(raw_ts.loc[is_iso], errors="coerce")
    if (~is_iso).any():
        parsed_ts.loc[~is_iso] = pd.to_datetime(
            raw_ts.loc[~is_iso], dayfirst=True, errors="coerce"
        )

    out = pd.DataFrame(
        {
            "timestamp_local": parsed_ts,
            "water_level_cm": pd.to_numeric(values, errors="coerce"),
        }
    ).dropna(subset=["timestamp_local", "water_level_cm"])
    if out.empty:
        raise SourceError(f"external CSV {path} contains no usable rows")

    out["date"] = out["timestamp_local"].dt.date
    out["source"] = "external-official"
    out["quality"] = "official_request_import"
    out["is_checked"] = 1
    out["is_partial"] = 0
    return out[
        ["date", "timestamp_local", "water_level_cm", "source", "quality", "is_checked", "is_partial"]
    ]


def load_daily_table(db_path: Path) -> pd.DataFrame:
    """
    Возвращает итоговую таблицу как pandas.DataFrame — удобно для
    дальнейшего анализа/экспорта в Polars:
        df = load_daily_table(Path("achleiten.sqlite"))
        pl.from_pandas(df)
    """
    with sqlite3.connect(db_path) as con:
        return pd.read_sql_query(
            "SELECT * FROM water_level_daily WHERE station_id = ? ORDER BY date",
            con,
            params=(STATION.danube_fis_id,),
        )


def export_csv(csv_path: Path, merged: pd.DataFrame) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    out = merged.copy()
    out["date"] = out["date"].astype(str)
    out["timestamp_local"] = _iso_local(out["timestamp_local"])
    out["timestamp_utc"] = pd.to_datetime(out["timestamp_utc"], utc=True).map(
        lambda x: x.isoformat() if pd.notna(x) else ""
    )
    out = out[
        [
            "date",
            "timestamp_local",
            "timestamp_utc",
            "water_level_cm",
            "source",
            "quality",
            "is_checked",
            "is_partial",
        ]
    ]
    out.to_csv(csv_path, index=False, encoding="utf-8-sig")


# ---------------------------------------------------------------------------
# 8. main
# ---------------------------------------------------------------------------

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Собирает суточные уровни воды Achleiten/Donau (км 2223.1) "
            "из eHYD + официальных оперативных источников."
        )
    )
    parser.add_argument("--db", type=Path, default=Path("achleiten.sqlite"), help="SQLite database")
    parser.add_argument("--csv", type=Path, default=Path("achleiten_water_level.csv"), help="CSV output")
    parser.add_argument(
        "--history-start",
        default="1990-01-01",
        help="Начало итогового ряда (YYYY-MM-DD), по умолчанию 1990-01-01",
    )
    parser.add_argument(
        "--external-csv",
        type=Path,
        default=None,
        help=(
            "CSV с официально предоставленными суточными значениями "
            "(date,water_level_cm) для закрытия разрыва 2024–2025"
        ),
    )
    parser.add_argument(
        "--skip-recent",
        action="store_true",
        help="Не обращаться к оперативным источникам (только eHYD + локальный кэш)",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Игнорировать накопленный кэш observations и собрать таблицу только из свежих данных",
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    history_start = date.fromisoformat(args.history_start)
    today_local = datetime.now(ZoneInfo(LOCAL_TZ)).date()

    session = build_session()
    frames: list[pd.DataFrame] = []
    errors: list[str] = []

    # --- 1. eHYD: проверенный архив -------------------------------------
    try:
        props = ehyd_find_station(session)
        entry = ehyd_daily_file_entry(props)
        logging.info(
            "eHYD: file %s, years %s..%s, file#%s",
            entry.get("file"),
            entry.get("filefrom"),
            entry.get("fileto"),
            entry.get("filenr"),
        )
        ehyd_frame, ehyd_headers = ehyd_download_daily(session, entry)
        unit = str(ehyd_headers.get("Einheit", "")).lower()
        if "cm" not in unit:
            raise SourceError(f"eHYD: unexpected unit {ehyd_headers.get('Einheit')!r}, expected cm")
        logging.info(
            "eHYD: parsed %d rows, %s .. %s, unit=%s, export=%s",
            len(ehyd_frame),
            ehyd_frame["date"].min(),
            ehyd_frame["date"].max(),
            ehyd_headers.get("Einheit"),
            ehyd_headers.get("Exportzeitraum"),
        )
        frames.append(ehyd_frame)
    except SourceError as exc:
        errors.append(f"eHYD: {exc}")
        logging.error("eHYD failed: %s", exc)

    # --- 1b. Официальные данные, полученные по запросу (опционально) -----
    if args.external_csv:
        try:
            ext_frame = load_external_official_csv(args.external_csv)
            logging.info(
                "external-official: parsed %d rows, %s .. %s",
                len(ext_frame),
                ext_frame["date"].min(),
                ext_frame["date"].max(),
            )
            frames.append(ext_frame)
        except SourceError as exc:
            errors.append(f"external-official: {exc}")
            logging.warning("external CSV failed: %s", exc)

    # --- 2. Оперативные официальные источники ---------------------------
    if not args.skip_recent:
        try:
            ooe_station_card(session)
            ooe_frame = ooe_fetch_daily(session)
            logging.info(
                "hydro.ooe: parsed %d rows, %s .. %s",
                len(ooe_frame),
                ooe_frame["date"].min(),
                ooe_frame["date"].max(),
            )
            frames.append(ooe_frame)
        except SourceError as exc:
            errors.append(f"hydro.ooe: {exc}")
            logging.warning("hydro.ooe failed: %s", exc)

        try:
            pegelonline_check_station(session)
            pl_frame = pegelonline_fetch_recent(session, days=30)
            logging.info(
                "PEGELONLINE: parsed %d daily aggregates, %s .. %s",
                len(pl_frame),
                pl_frame["date"].min(),
                pl_frame["date"].max(),
            )
            frames.append(pl_frame)
        except SourceError as exc:
            errors.append(f"PEGELONLINE: {exc}")
            logging.warning("PEGELONLINE failed: %s", exc)

        try:
            fis_frame = danube_fis_fetch_recent(session)
            logging.info(
                "Danube FIS: parsed %d recent values, %s .. %s",
                len(fis_frame),
                fis_frame["date"].min(),
                fis_frame["date"].max(),
            )
            frames.append(fis_frame)
        except SourceError as exc:
            errors.append(f"DanubeFIS: {exc}")
            logging.warning("Danube FIS failed: %s", exc)

    # --- 3. Накопленный кэш (не теряем прошлые оперативные данные) ------
    cached = pd.DataFrame()
    if args.db.exists() and not args.rebuild:
        try:
            cached = load_observations(args.db)
            if not cached.empty:
                cached["date"] = pd.to_datetime(cached["date"]).dt.date
                cached["timestamp_local"] = pd.to_datetime(
                    cached["timestamp_local"], utc=True, errors="coerce"
                ).dt.tz_convert(LOCAL_TZ)
                cached["timestamp_utc"] = pd.to_datetime(cached["timestamp_utc"], utc=True, errors="coerce")
                if "is_partial" not in cached.columns:
                    cached["is_partial"] = 0
                logging.info("Cache: loaded %d observation rows", len(cached))
                frames.append(
                    cached[
                        [
                            "date",
                            "timestamp_local",
                            "water_level_cm",
                            "source",
                            "quality",
                            "is_checked",
                            "is_partial",
                        ]
                    ]
                )
        except Exception as exc:  # noqa: BLE001 - кэш не должен ронять сбор
            logging.warning("Cannot read cache %s: %s", args.db, exc)

    if not frames:
        logging.error("No data collected. Errors:\n  - %s", "\n  - ".join(errors))
        return 2

    # --- 4. Слияние и отчёт --------------------------------------------
    merged = merge_sources(frames, history_start=history_start)
    if merged.empty:
        logging.error("Merged table is empty")
        return 2

    report = coverage_report(merged, history_start, today_local)
    logging.info(
        "Merged: %d daily rows, %s .. %s",
        len(merged),
        merged["date"].min(),
        merged["date"].max(),
    )
    logging.info(
        "Coverage: %d/%d days, missing=%d",
        report["rows_present"],
        report["rows_expected"],
        report["missing_days_total"],
    )
    for gap in report["gaps"]:
        logging.warning(
            "GAP: %s .. %s (%d days) — no official open daily data",
            gap["start"],
            gap["end"],
            gap["days"],
        )
    for src in report["sources"]:
        logging.info(
            "  source %-13s %s .. %s (%d rows)",
            src["source"],
            src["first_date"],
            src["last_date"],
            src["rows"],
        )

    # --- 5. Сохранение ---------------------------------------------------
    # В observations пишем ВСЕ источники (а не только победителей слияния):
    # это сохраняет резервные значения и позволяет пересобрать таблицу,
    # если приоритетный источник временно недоступен.
    for frame in frames:
        if frame is not None and not frame.empty:
            save_observations(args.db, normalize_frame(frame))
    save_daily_table(args.db, merged, history_end=today_local)
    export_csv(args.csv, merged)

    report_path = args.db.with_suffix(".coverage.json")
    report_path.write_text(
        json.dumps(
            {
                "station": {
                    "name": STATION.name,
                    "river": STATION.river,
                    "km": STATION.km,
                    "hzb_nr": STATION.hzb_nr,
                    "danube_fis_id": STATION.danube_fis_id,
                },
                "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "errors": errors,
                **report,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print()
    print(f"SQLite : {args.db}  (tables: observations, water_level_daily)")
    print(f"CSV    : {args.csv}")
    print(f"Report : {report_path}")
    print(f"Rows   : {len(merged)} daily values ({merged['date'].min()} .. {merged['date'].max()})")
    if report["gaps"]:
        print("Gaps (official open data unavailable):")
        for gap in report["gaps"]:
            print(f"  {gap['start']} .. {gap['end']}  ({gap['days']} days)")
    if errors:
        print("Source errors (non-fatal):")
        for err in errors:
            print(f"  - {err}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
