"""Reading and parsing logic for INMET BDMEP data.

Each annual ZIP holds one CSV per station: Latin-1, ``;`` separator, eight
metadata lines (``REGIAO:;N``...), a header line and one line per hour, each
ending with ``;``. Two layouts coexist:

- until 2018: ``AAAA-MM-DD`` / ``HH:MM`` and missing values as ``-9999``;
- from 2019: ``AAAA/MM/DD`` / ``HHMM UTC`` and missing values as empty fields.

Decimals use a comma and may omit the leading zero (``,2``, ``-,5``). The
reader decodes Latin-1 explicitly, reads every field as text, maps the
columns by header name (not by position) and converts strictly: a value that
is neither a number nor a missing-value marker raises ``ValueError`` instead
of becoming null. ``data_hora`` is UTC, as the header states.
"""

from __future__ import annotations

import csv
import dataclasses
import datetime as dt
import io
import re
import unicodedata
import zipfile
from pathlib import Path
from typing import IO

try:
    import polars as pl
    from tqdm import tqdm
except ImportError as exc:
    raise ImportError(
        "inmet_fetcher.reader requer o extra 'analysis': "
        "uv add 'inmet-fetcher[analysis]' "
        "--index https://index.quantilica.com/simple/"
    ) from exc

from .storage import DataRepository

# Prefixo do cabeçalho já normalizado (sem acento, minúsculo) → cabeçalho cru
# canônico da fonte. Os cabeçalhos variam entre anos (acentos, caixa da unidade,
# espaço depois de "MAX."), por isso o casamento é por prefixo normalizado e cada
# coluna deve aparecer uma vez. O texto devolvido é o cabeçalho de 2026, o mesmo
# que o contrato declara em ``nome_na_fonte``: assim os membros de um ZIP, mesmo
# com grafias diferentes, formam um quadro só.
_COL_PREFIXES = [
    ("precipitacao total", "PRECIPITAÇÃO TOTAL, HORÁRIO (mm)"),
    (
        "pressao atmosferica ao nivel",
        "PRESSAO ATMOSFERICA AO NIVEL DA ESTACAO, HORARIA (mB)",
    ),
    ("pressao atmosferica max", "PRESSÃO ATMOSFERICA MAX.NA HORA ANT. (AUT) (mB)"),
    ("pressao atmosferica min", "PRESSÃO ATMOSFERICA MIN. NA HORA ANT. (AUT) (mB)"),
    ("radiacao global", "RADIACAO GLOBAL (Kj/m²)"),
    ("temperatura do ar", "TEMPERATURA DO AR - BULBO SECO, HORARIA (°C)"),
    ("temperatura do ponto de orvalho", "TEMPERATURA DO PONTO DE ORVALHO (°C)"),
    ("temperatura maxima", "TEMPERATURA MÁXIMA NA HORA ANT. (AUT) (°C)"),
    ("temperatura minima", "TEMPERATURA MÍNIMA NA HORA ANT. (AUT) (°C)"),
    ("temperatura orvalho max", "TEMPERATURA ORVALHO MAX. NA HORA ANT. (AUT) (°C)"),
    ("temperatura orvalho min", "TEMPERATURA ORVALHO MIN. NA HORA ANT. (AUT) (°C)"),
    ("umidade rel. max", "UMIDADE REL. MAX. NA HORA ANT. (AUT) (%)"),
    ("umidade rel. min", "UMIDADE REL. MIN. NA HORA ANT. (AUT) (%)"),
    ("umidade relativa do ar", "UMIDADE RELATIVA DO AR, HORARIA (%)"),
    ("vento, direcao", "VENTO, DIREÇÃO HORARIA (gr) (° (gr))"),
    ("vento, rajada", "VENTO, RAJADA MAXIMA (m/s)"),
    ("vento, velocidade", "VENTO, VELOCIDADE HORARIA (m/s)"),
]

_MEASURE_HEADERS = [header for _, header in _COL_PREFIXES]

# Coluna de data e hora que o conversor monta a partir de "Data" e "Hora UTC".
INSTANT_HEADER = "Data Hora UTC"

# Metadados do topo do CSV, por posição: (início do rótulo normalizado, rótulo
# canônico). O rótulo canônico é o de 2026 e é o nome da coluna de texto; o
# contrato o declara em ``nome_na_fonte``. Os rótulos de outros anos (acentuados,
# ou com o acento corrompido em 2019) só precisam começar igual.
_META_LABELS = [
    ("regi", "REGIAO:"),
    ("uf", "UF:"),
    ("esta", "ESTACAO:"),
    ("codi", "CODIGO (WMO):"),
    ("lati", "LATITUDE:"),
    ("long", "LONGITUDE:"),
    ("alti", "ALTITUDE:"),
    ("data", "DATA DE FUNDACAO:"),
]
_L_REGIAO, _L_UF, _L_ESTACAO, _L_WMO, _L_LAT, _L_LON, _L_ALT, _L_FUNDACAO = (
    label for _, label in _META_LABELS
)

# Nome do instante e das medidas no resultado tipado (os do contrato).
MEASURE_COLS = [
    "precipitacao_total",
    "pressao_atmosferica",
    "pressao_atmosferica_maxima",
    "pressao_atmosferica_minima",
    "radiacao_global",
    "temperatura_ar",
    "temperatura_orvalho",
    "temperatura_maxima",
    "temperatura_minima",
    "temperatura_orvalho_maxima",
    "temperatura_orvalho_minima",
    "umidade_relativa_maxima",
    "umidade_relativa_minima",
    "umidade_relativa",
    "vento_direcao",
    "vento_rajada_maxima",
    "vento_velocidade",
]
INSTANT_COL = "data_hora_observacao"

ENCODING = "latin-1"
METADATA_LINES = 8
# Só serve para descartar as horas sem nenhuma medida; o ``-9999`` como nulo de
# cada medida é a sentinela declarada no contrato.
MISSING_VALUES = ("", "-9999")
# Nome do arquivo de estação: ..._<início DD-MM-AAAA>_A_<fim DD-MM-AAAA>.CSV
_MEMBER_RANGE = re.compile(r"_(\d{2}-\d{2}-\d{4})_A_(\d{2}-\d{2}-\d{4})\.csv$", re.I)


def _normalize(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore")
    return ascii_name.decode().lower().strip()


def _rename_col(name: str) -> str | None:
    normalized = _normalize(name)
    for prefix, header in _COL_PREFIXES:
        if normalized.startswith(prefix):
            return header
    return None


def _read_text(f: IO[bytes] | str | Path | bytes) -> str:
    """Decode a station CSV given as bytes, binary file object or path."""
    if isinstance(f, bytes):
        raw = f
    elif isinstance(f, str | Path):
        raw = Path(f).read_bytes()
    else:
        raw = f.read()
    return raw.decode(ENCODING)


def _parse_float(s: str) -> float | None:
    try:
        return float(s.replace(",", "."))
    except (ValueError, AttributeError):
        return None


def _metadata_text(lines: list[str]) -> dict[str, str]:
    """Os oito metadados do topo do CSV como texto, sob o rótulo canônico."""
    rows = list(csv.reader(lines, delimiter=";"))
    if len(rows) < METADATA_LINES:
        raise ValueError(f"Esperadas {METADATA_LINES} linhas de metadados")
    meta: dict[str, str] = {}
    for (start, label), row in zip(_META_LABELS, rows, strict=False):
        found = re.sub(r"[^a-z]", "", _normalize(row[0] if row else ""))
        if not found.startswith(start):
            raise ValueError(
                f"Metadado {label!r} esperado, veio {row[0] if row else ''!r}"
            )
        meta[label] = row[1] if len(row) > 1 else ""
    # A data de fundação segue como o arquivo a escreve (AAAA-MM-DD ou DD/MM/AA): o
    # contrato a lê (formatos ymd e dmy2, com o pivô declarado).
    meta[_L_FUNDACAO] = meta[_L_FUNDACAO].strip()
    return meta


def _data_fundacao(text: str) -> dt.date | None:
    """Data de fundação lida pelo contrato (``ymd`` e ``dmy2``), uma só linha.

    Raises:
        ValueError: Se o texto não é uma data de nenhum dos formatos do contrato.
    """
    from inmet_fetcher.schema import contrato

    base = contrato("bdmep")
    campo = [x for x in base.fields if x.name == "data_fundacao"]
    partial = dataclasses.replace(base, fields=campo)
    frame = pl.DataFrame({_L_FUNDACAO: [text]}, schema={_L_FUNDACAO: pl.String})
    return _conform(frame, partial)["data_fundacao"][0]


def _parse_metadata(lines: list[str]) -> dict:
    meta = _metadata_text(lines)
    try:
        data_fundacao = _data_fundacao(meta[_L_FUNDACAO])
    except ValueError:
        data_fundacao = None
    return {
        "sigla_regiao": meta[_L_REGIAO],
        "sigla_uf": meta[_L_UF],
        "nome_estacao": meta[_L_ESTACAO],
        "codigo_wmo": meta[_L_WMO],
        "latitude": _parse_float(meta[_L_LAT]),
        "longitude": _parse_float(meta[_L_LON]),
        "altitude": _parse_float(meta[_L_ALT]),
        "data_fundacao": data_fundacao,
    }


def read_metadata(f) -> dict:
    """Read and parse metadata from a station CSV file.

    Args:
        f: The station CSV as bytes, a binary file object (ex: from
            ``ZipFile.open``) or a path.

    Returns:
        A dictionary with the parsed metadata, under the names of the lake
        contract (``codigo_wmo``, ``sigla_uf``, ``latitude``...). A coordinate,
        altitude or foundation date that is not valid comes as ``None``.
    """
    return _parse_metadata(_read_text(f).splitlines()[:METADATA_LINES])


def _conform(frame: pl.DataFrame, contract) -> pl.DataFrame:
    """Type ``frame`` (all text, source headers) with the engine of the lake."""
    from quantilica.analytics.lake_tipos import TiposError, conform_polars

    try:
        return conform_polars(frame, contract).data  # type: ignore[return-value]
    except TiposError as exc:
        raise ValueError(str(exc)) from exc


def _station_text_frame(text: str, drop_empty: bool = True) -> pl.DataFrame:
    """Observations of one station as text, under the source headers.

    The 17 measurements keep the text of the file (``-9999`` and the decimal
    comma included); ``Data`` and ``Hora UTC`` become one ISO instant under
    :data:`INSTANT_HEADER`. The types come from the contract.
    """
    lines = text.splitlines()
    body = "\n".join(lines[METADATA_LINES:])
    raw = pl.read_csv(
        io.StringIO(body),
        separator=";",
        infer_schema=False,
        truncate_ragged_lines=False,
    )
    # Toda linha termina com ";": a última coluna não tem nome e vem vazia.
    unnamed = [c for c in raw.columns if not c.strip()]
    for column in unnamed:
        if raw[column].drop_nulls().str.strip_chars().ne("").any():
            raise ValueError(f"Coluna sem nome com valores: {column!r}")
    named = [c for c in raw.columns if c.strip()]
    layout: dict[str, str] = {}
    for column in named:
        normalized = _normalize(column)
        if normalized.startswith("data"):
            layout[column] = "data"
        elif normalized.startswith("hora"):
            layout[column] = "hora"
        elif (header := _rename_col(column)) is not None:
            layout[column] = header
    unknown = [c for c in named if c not in layout]
    if unknown:
        raise ValueError(f"Cabeçalhos não reconhecidos: {unknown}")
    mapped = list(layout.values())
    expected = {"data", "hora", *_MEASURE_HEADERS}
    if len(set(mapped)) != len(mapped) or set(mapped) != expected:
        raise ValueError(f"Cabeçalho fora do layout: {named}")
    d = raw.select(named).rename(layout)
    if drop_empty:
        d = d.filter(
            pl.any_horizontal(
                ~pl.col(c).str.strip_chars().is_in(MISSING_VALUES)
                for c in _MEASURE_HEADERS
            ).fill_null(False)
        )
    # "AAAA-MM-DD" ou "AAAA/MM/DD"; "HH:MM" ou "HHMM UTC" → "AAAA-MM-DDTHH:MM:00".
    hora = pl.col("hora").str.replace(" UTC", "", literal=True)
    hora = hora.str.replace(":", "", literal=True).str.strip_chars()
    data = pl.col("data").str.strip_chars().str.replace_all("/", "-", literal=True)
    return d.with_columns(
        (data + "T" + hora.str.slice(0, 2) + ":" + hora.str.slice(2) + ":00").alias(
            INSTANT_HEADER
        )
    ).select([INSTANT_HEADER, *_MEASURE_HEADERS])


def read_station_data(f, *, drop_empty: bool = True) -> pl.DataFrame:
    """Read and parse observation data from a station CSV file.

    Args:
        f: The station CSV as bytes, a binary file object (ex: from
            ``ZipFile.open``) or a path.
        drop_empty: Drop hours in which every measurement is missing.

    Returns:
        A Polars DataFrame with the 17 measurements (``Float64``) and
        ``data_hora_observacao`` (``Datetime`` in UTC), under the names of the
        lake contract.

    Raises:
        ValueError: If a header is not recognized, a column is missing or
            repeated, or a value is neither a number nor a missing marker.
    """
    from inmet_fetcher.schema import contrato

    text = _station_text_frame(_read_text(f), drop_empty=drop_empty)
    base = contrato("bdmep")
    keep = {INSTANT_COL, *MEASURE_COLS}
    partial = dataclasses.replace(
        base, fields=[x for x in base.fields if x.name in keep]
    )
    return _conform(text, partial)


def _member_end(filename: str) -> dt.date | None:
    match = _MEMBER_RANGE.search(filename)
    if not match:
        return None
    return dt.datetime.strptime(match.group(2), "%d-%m-%Y").date()


def _latest_member_per_station(
    members: list[tuple[str, dict[str, str]]],
) -> list[tuple[str, dict[str, str]]]:
    """Keep one member per station: the extract that ends last.

    Some annual ZIPs (ex: 2026) carry two extracts per station, one ending on
    31/08 and another on 30/09; the later one supersedes the earlier.
    """
    by_station: dict[str, list[tuple[str, dict[str, str]]]] = {}
    for name, meta in members:
        by_station.setdefault(meta[_L_WMO], []).append((name, meta))
    kept = []
    for code, items in by_station.items():
        if len(items) == 1:
            kept.append(items[0])
            continue
        ends = [_member_end(name) for name, _ in items]
        if None in ends or len(set(ends)) != len(ends):
            raise ValueError(
                f"Estação {code} com mais de um arquivo e sem período distinto: "
                f"{[name for name, _ in items]}"
            )
        dated = [
            (end, item)
            for end, item in zip(ends, items, strict=True)
            if end is not None
        ]
        kept.append(max(dated, key=lambda pair: pair[0])[1])
    return kept


def _as_utc(value: str) -> dt.datetime:
    moment = dt.datetime.fromisoformat(value)
    if moment.tzinfo is None:
        return moment.replace(tzinfo=dt.UTC)
    return moment.astimezone(dt.UTC)


def read_zipfile_text(
    filepath: Path,
    *,
    uf: list[str] | None = None,
    station: list[str] | None = None,
    drop_empty: bool = True,
) -> pl.DataFrame:
    """Read an INMET BDMEP ZIP as text, under the source headers.

    This is what the lake converter hands to the typed writer: every column is
    text (the measurements as the file writes them, ``-9999`` included), the
    instant is one ISO text under :data:`INSTANT_HEADER` and the eight metadata
    lines of each station are repeated on its rows under their labels
    (``REGIAO:``, ``UF:``...). The names and types of the Parquet come from the
    contract. When the ZIP holds more than one extract of the same station, only
    the one ending last is read. A ZIP with no station gives an empty frame
    without columns.

    Raises:
        ValueError: On a malformed station file, two extracts of a station
            that cannot be told apart, or a repeated (station, hour).
    """
    frames = []
    with zipfile.ZipFile(filepath) as z:
        names = [info.filename for info in z.infolist() if not info.is_dir()]
        members = [
            (
                name,
                _metadata_text(_read_text(z.read(name)).splitlines()[:METADATA_LINES]),
            )
            for name in names
        ]
        members = _latest_member_per_station(members)
        for name, meta in tqdm(
            members, desc=Path(filepath).name, leave=False, dynamic_ncols=True
        ):
            if uf and meta[_L_UF] not in uf:
                continue
            if station and meta[_L_WMO] not in station:
                continue
            try:
                d = _station_text_frame(_read_text(z.read(name)), drop_empty=drop_empty)
            except (ValueError, pl.exceptions.PolarsError) as exc:
                raise ValueError(f"{filepath}:{name}: {exc}") from exc
            d = d.with_columns(
                [
                    pl.lit(value, dtype=pl.String).alias(label)
                    for label, value in meta.items()
                ]
            )
            frames.append(d)
    if not frames:
        return pl.DataFrame()
    data = pl.concat(frames)
    repeated = data.group_by(_L_WMO, INSTANT_HEADER).len().filter(pl.col("len") > 1)
    if repeated.height:
        raise ValueError(
            f"{filepath}: {repeated.height} pares (estação, hora) repetidos"
        )
    return data


def read_zipfile(
    filepath: Path,
    *,
    uf: list[str] | None = None,
    station: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
    drop_empty: bool = True,
) -> pl.DataFrame:
    """Read and parse all CSV files inside an INMET BDMEP ZIP archive.

    When the ZIP holds more than one extract of the same station, only the
    one ending last is read.

    Args:
        filepath: The path to the ZIP archive.
        uf: Optional list of UFs to filter stations by.
        station: Optional list of WMO station codes to filter by.
        start: Optional start datetime (ISO format; naive values are UTC).
        end: Optional end datetime (ISO format; naive values are UTC).
        drop_empty: Drop hours in which every measurement is missing.

    Returns:
        A Polars DataFrame with the combined data from the ZIP archive, typed
        and named as the lake contract (``codigo_wmo``, ``sigla_uf``,
        ``data_hora_observacao``, ``temperatura_ar``...).

    Raises:
        ValueError: On a malformed station file, two extracts of a station
            that cannot be told apart, a repeated (station, hour) or a value
            that is neither a number nor a missing-value marker.
    """
    from inmet_fetcher.schema import contrato

    text = read_zipfile_text(filepath, uf=uf, station=station, drop_empty=drop_empty)
    if text.width == 0:
        return pl.DataFrame()
    try:
        data = _conform(text, contrato("bdmep"))
    except ValueError as exc:
        raise ValueError(f"{filepath}: {exc}") from exc
    if start:
        data = data.filter(pl.col(INSTANT_COL) >= _as_utc(start))
    if end:
        data = data.filter(pl.col(INSTANT_COL) <= _as_utc(end))
    return data


def find_zipfiles(
    data_dir: Path, years: list[int] | None = None, *, latest_only: bool = True
) -> list[Path]:
    """Locate INMET BDMEP ZIPs under ``bdmep/{year}/*.zip`` (Padrão B).

    Args:
        data_dir: The root data directory.
        years: Optional list of years to locate. If None, finds all years.
        latest_only: Return only the most recent ZIP of each year (by the
            date stamped in the file name). The current year's ZIP is
            republished monthly and each version holds the whole year so far,
            so reading several versions would repeat the same hours.

    Returns:
        A list of Path objects for the found ZIP files.
    """
    repo = DataRepository(data_dir)
    zips: list[Path] = []
    if years:
        for year in years:
            year_dir = repo.dataset_path("bdmep", str(year))
            if year_dir.exists():
                zips.extend(sorted(year_dir.glob("*.zip")))
    else:
        bdmep_root = repo.dataset_path("bdmep")
        if bdmep_root.exists():
            zips.extend(sorted(bdmep_root.rglob("*.zip")))

    zips = sorted(set(zips))
    if latest_only:
        latest: dict[Path, Path] = {}
        for path in zips:
            latest[path.parent] = path  # ordenado: o último é o carimbo mais novo
        zips = sorted(latest.values())
    return zips


def read(
    data_dir: Path,
    years: list[int] | None = None,
    uf: list[str] | None = None,
    station: list[str] | None = None,
    start: str | None = None,
    end: str | None = None,
) -> pl.DataFrame:
    """Read and concatenate observation data from multiple INMET BDMEP ZIP archives.

    Only the most recent ZIP of each year is read (see ``find_zipfiles``).

    Args:
        data_dir: The root data directory containing the ZIP files.
        years: Optional list of years to read.
        uf: Optional list of UFs to filter stations by.
        station: Optional list of WMO station codes to filter by.
        start: Optional start datetime (ISO format; naive values are UTC).
        end: Optional end datetime (ISO format; naive values are UTC).

    Returns:
        A Polars DataFrame containing the combined observation data.

    Raises:
        FileNotFoundError: If no ZIP files are found for the specified criteria.
    """
    zips = find_zipfiles(data_dir, years)
    if not zips:
        raise FileNotFoundError(f"Nenhum ZIP encontrado em {data_dir}")
    frames = [
        read_zipfile(z, uf=uf, station=station, start=start, end=end)
        for z in tqdm(zips, desc="lendo ZIPs", dynamic_ncols=True)
    ]
    if not frames:
        return pl.DataFrame()
    return pl.concat(frames)


def read_stations(data_dir: Path, years: list[int] | None = None) -> pl.DataFrame:
    """Read and compile station metadata from INMET BDMEP ZIP archives.

    Args:
        data_dir: The root data directory containing the ZIP files.
        years: Optional list of years to read.

    Returns:
        A Polars DataFrame containing unique station metadata.

    Raises:
        FileNotFoundError: If no ZIP files are found for the specified criteria.
    """
    zips = find_zipfiles(data_dir, years)
    if not zips:
        raise FileNotFoundError(f"Nenhum ZIP encontrado em {data_dir}")
    records = []
    for filepath in tqdm(zips, desc="lendo ZIPs", dynamic_ncols=True):
        with zipfile.ZipFile(filepath) as z:
            for zf in z.infolist():
                if not zf.is_dir():
                    records.append(read_metadata(z.read(zf.filename)))
    if not records:
        return pl.DataFrame()
    df = pl.DataFrame({k: [r[k] for r in records] for k in records[0]})
    return df.unique(subset=["codigo_wmo"]).sort("codigo_wmo")
