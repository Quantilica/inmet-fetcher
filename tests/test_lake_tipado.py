"""Tests for the typed Parquet of the INMET BDMEP lake (column contract)."""

from __future__ import annotations

import datetime as dt
import json
import zipfile
from importlib import resources
from pathlib import Path

import pytest

pytest.importorskip("quantilica.analytics.lake")
pytest.importorskip("duckdb")

import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from quantilica.analytics.lake import check_dataset  # noqa: E402
from quantilica.analytics.lake_nomes import (  # noqa: E402
    nome_conforma,
    tipo_logico_de_arrow,
    tipos_logicos_esperados,
)
from quantilica.analytics.schema import DataContract  # noqa: E402

from inmet_fetcher.lake import DATASET_ID, SOURCE_ID, contrato, converter  # noqa: E402
from tests.conftest import CSV_HEADER, make_station_csv  # noqa: E402

FLOAT = "double"
EXPECTED = {
    "codigo_wmo": "string",
    "nome_estacao": "string",
    "sigla_uf": "string",
    "sigla_regiao": "string",
    "latitude": FLOAT,
    "longitude": FLOAT,
    "altitude": FLOAT,
    "data_fundacao": "date32[day]",
    "data_hora_observacao": "timestamp[us, tz=UTC]",
    **{
        name: FLOAT
        for name in (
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
        )
    },
}

# Layout até 2018: AAAA-MM-DD, HH:MM, -9999 para ausente, fundação em ISO.
ROWS_OLD = [
    "2015-01-01;00:00;-9999;886,8;887,0;886,5;-9999;20,1;19,0;20,5;19,9;19,2;18,8;90;85;88;330;5,3;,5;",
    "2015-01-01;01:00;0,2;886,5;886,8;886,2;-9999;19,8;18,9;20,1;19,5;19,0;18,5;91;88;89;320;4,1;-,5;",
    "2015-01-01;02:00;-9999;-9999;-9999;-9999;-9999;-9999;-9999;-9999;-9999;-9999;-9999;-9999;-9999;-9999;-9999;-9999;-9999;",
]
# Layout desde 2019: AAAA/MM/DD, HHMM UTC, vazio para ausente, fundação DD/MM/AA.
ROWS_NEW = [
    "2022/01/01;0000 UTC;;887,7;887,7;887,2;;19,9;18,5;20,8;19,8;18,6;18,1;92;85;92;9;4,5;1,1;",
    "2022/01/01;0100 UTC;,2;887,5;887,7;887,4;12,5;19,5;18,3;19,9;19,4;18,5;18,0;93;90;93;10;3,0;1,0;",
]


def _zip_of(raw: Path, name: str, members: dict[str, bytes]) -> Path:
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / name
    with zipfile.ZipFile(path, "w") as z:
        for member, data in members.items():
            z.writestr(member, data)
    return path


def _convert(tmp_path: Path, year: str, csv: bytes):
    raw, lake = tmp_path / "raw", tmp_path / "lake"
    _zip_of(
        raw,
        f"inmet-bdmep_{year}@{year}0101.zip",
        {f"INMET_CO_DF_A001_BRASILIA_01-01-{year}_A_31-12-{year}.CSV": csv},
    )
    return converter.convert(raw, lake), lake


def _parquet(lake: Path) -> Path:
    [parquet] = sorted((lake / SOURCE_ID / DATASET_ID).rglob("*.parquet"))
    return parquet


# --- contrato empacotado ---------------------------------------------------------------


def test_contract_is_packaged_and_found_by_importlib_resources() -> None:
    resource = (
        resources.files("inmet_fetcher") / "contratos" / f"{DATASET_ID}.columns.toml"
    )
    assert resource.is_file()

    contract = contrato(DATASET_ID)

    assert isinstance(contract, DataContract)
    assert contract.dataset_id == DATASET_ID
    assert contract.version == 3
    assert contract.conformado
    assert contract.colunas_extras == "erro"
    assert contract.max_invalid_frac == 0.0
    assert contrato(DATASET_ID) is contract  # cached


def test_every_packaged_contract_belongs_to_a_dataset() -> None:
    folder = resources.files("inmet_fetcher") / "contratos"
    names = {
        item.name.removesuffix(".columns.toml")
        for item in folder.iterdir()
        if item.name.endswith(".columns.toml")
    }
    assert names == set(converter.datasets())


def test_missing_contract_is_an_error() -> None:
    with pytest.raises(FileNotFoundError, match="nao-existe"):
        contrato("nao-existe")


def test_contract_definition_names_and_descriptions() -> None:
    contract = contrato(DATASET_ID)

    contract.check_definition()
    assert {f.name: f.tipo for f in contract.fields}.keys() == EXPECTED.keys()
    for f in contract.fields:
        assert f.description, f.name
        assert f.description.rstrip().endswith("."), f.name
        assert f.nome_na_fonte, f.name
        assert nome_conforma(f.name), f.name
        assert f.required, f.name
        if f.tipo == "float64":
            assert f.separador_decimal == ",", f.name
            assert f.unidade, f.name
    assert {f.name for f in contract.fields if f.chave_cruzamento} == {
        "codigo_wmo",
        "data_hora_observacao",
    }


def test_contract_survives_a_toml_round_trip() -> None:
    contract = contrato(DATASET_ID)

    again = DataContract.from_toml(contract.to_toml())

    assert again.sha256() == contract.sha256()
    assert [f.name for f in again.fields] == [f.name for f in contract.fields]


def test_missing_value_is_a_documented_sentinel_of_each_measure() -> None:
    by_name = {f.name: f for f in contrato(DATASET_ID).fields}
    for name in EXPECTED:
        if name.startswith(("pre", "rad", "temp", "umid", "vento")):
            assert by_name[name].sentinelas == ("-9999",), name
    assert by_name["altitude"].sentinelas == ("F", "NULL")
    assert by_name["latitude"].sentinelas == ()


# --- conversão ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("year", "rows", "founded"),
    [
        ("2015", ROWS_OLD, "2000-05-07"),
        ("2022", ROWS_NEW, "07/05/00"),
    ],
    ids=["layout-ate-2018", "layout-desde-2019"],
)
def test_names_and_types_of_the_contract(
    tmp_path: Path, year: str, rows: list[str], founded: str
) -> None:
    header = CSV_HEADER
    csv = make_station_csv(
        data_fundacao=founded, data_rows=rows, codigo_wmo="A001", uf="DF"
    )
    assert header.encode("latin-1") in csv
    result, lake = _convert(tmp_path, year, csv)

    assert (result.converted, result.skipped, result.errors) == (1, 0, [])
    parquet = _parquet(lake)
    schema = pq.read_schema(parquet)
    assert {f.name: str(f.type) for f in schema} == EXPECTED
    assert schema.names == [f.name for f in contrato(DATASET_ID).fields]
    for f in schema:
        assert not pa.types.is_large_string(f.type), f.name
        assert not pa.types.is_null(f.type), f.name
        expected = tipos_logicos_esperados(f.name)
        if expected is not None:
            assert tipo_logico_de_arrow(str(f.type)) in expected, f.name
    assert check_dataset(lake / SOURCE_ID / DATASET_ID) == []

    footer = pq.read_metadata(parquet).metadata
    assert json.loads(footer.get(b"quantilica.cast_nulls", b"{}")) == {}


def test_old_layout_values_and_sentinel(tmp_path: Path) -> None:
    csv = make_station_csv(
        data_fundacao="2000-05-07", data_rows=ROWS_OLD, estacao="BRASILIA", uf="DF"
    )
    _, lake = _convert(tmp_path, "2015", csv)

    table = pq.read_table(_parquet(lake))
    rows = table.to_pylist()
    assert len(rows) == 2  # a hora toda ausente (-9999) é descartada
    first, second = rows
    assert first["data_hora_observacao"] == dt.datetime(2015, 1, 1, 0, 0, tzinfo=dt.UTC)
    assert first["precipitacao_total"] is None  # -9999
    assert first["radiacao_global"] is None
    assert first["pressao_atmosferica"] == pytest.approx(886.8)
    assert first["vento_velocidade"] == pytest.approx(0.5)  # ",5"
    assert second["vento_velocidade"] == pytest.approx(-0.5)  # "-,5"
    assert second["precipitacao_total"] == pytest.approx(0.2)
    assert first["sigla_uf"] == "DF"
    assert first["sigla_regiao"] == "Norte"
    assert first["nome_estacao"] == "BRASILIA"
    assert first["codigo_wmo"] == "A001"  # texto
    assert first["latitude"] == pytest.approx(-3.103)
    assert first["data_fundacao"] == dt.date(2000, 5, 7)


def test_new_layout_values_empty_is_null_and_two_digit_year(tmp_path: Path) -> None:
    csv = make_station_csv(data_fundacao="07/05/00", data_rows=ROWS_NEW)
    _, lake = _convert(tmp_path, "2022", csv)

    rows = pq.read_table(_parquet(lake)).to_pylist()
    first, second = rows
    assert first["data_hora_observacao"] == dt.datetime(2022, 1, 1, 0, 0, tzinfo=dt.UTC)
    assert second["data_hora_observacao"] == dt.datetime(
        2022, 1, 1, 1, 0, tzinfo=dt.UTC
    )
    assert first["precipitacao_total"] is None  # campo vazio
    assert second["precipitacao_total"] == pytest.approx(0.2)  # ",2"
    assert first["data_fundacao"] == dt.date(2000, 5, 7)  # DD/MM/AA


@pytest.mark.parametrize("raw", ["F", "NULL", ""])
def test_altitude_that_is_not_a_number_is_null(tmp_path: Path, raw: str) -> None:
    csv = make_station_csv(altitude=raw, data_rows=ROWS_NEW)
    _, lake = _convert(tmp_path, "2022", csv)

    assert {r["altitude"] for r in pq.read_table(_parquet(lake)).to_pylist()} == {None}


def test_non_numeric_measure_fails_the_year_with_the_engine_message(
    tmp_path: Path,
) -> None:
    bad = [ROWS_NEW[0].replace(";19,9;", ";19,9x;", 1)]
    result, lake = _convert(tmp_path, "2022", make_station_csv(data_rows=bad))

    assert result.converted == 0
    [error] = result.errors
    assert "temperatura_ar" in error and "19,9x" in error
    assert list(lake.rglob("*.parquet")) == []


def test_non_numeric_coordinate_fails_the_year(tmp_path: Path) -> None:
    result, _ = _convert(
        tmp_path, "2022", make_station_csv(latitude="N/D", data_rows=ROWS_NEW)
    )

    assert result.converted == 0
    assert "latitude" in result.errors[0]


def test_unknown_metadata_label_or_extra_column_fails(tmp_path: Path) -> None:
    csv = make_station_csv(data_rows=ROWS_NEW).replace(b"UF:;", b"ESTADO:;")
    result, _ = _convert(tmp_path, "2022", csv)

    assert result.converted == 0
    assert "Metadado" in result.errors[0]


def test_second_run_skips_and_contract_is_in_the_footer(tmp_path: Path) -> None:
    result, lake = _convert(tmp_path, "2022", make_station_csv(data_rows=ROWS_NEW))
    assert result.converted == 1

    footer = pq.read_metadata(_parquet(lake)).metadata
    assert footer[b"quantilica.contract.id"].decode() == DATASET_ID
    assert footer[b"quantilica.schema_version"].decode() == "2"
    assert (
        footer[b"quantilica.contract.sha256"].decode() == contrato(DATASET_ID).sha256()
    )

    again = converter.convert(tmp_path / "raw", lake)
    assert (again.converted, again.skipped, again.errors) == (0, 1, [])


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("2000-05-07", dt.date(2000, 5, 7)),
        ("07/05/2000", dt.date(2000, 5, 7)),
        ("07/05/00", dt.date(2000, 5, 7)),
        ("31/12/68", dt.date(2068, 12, 31)),  # pivo_ano = 69: 00 a 68 valem 20aa
        ("01/01/69", dt.date(1969, 1, 1)),  # 69 a 99 valem 19aa
        ("30/06/99", dt.date(1999, 6, 30)),
    ],
)
def test_data_fundacao_do_contrato_com_ano_de_dois_digitos(
    tmp_path: Path, texto: str, esperado: dt.date
) -> None:
    csv = make_station_csv(data_fundacao=texto, data_rows=ROWS_NEW)
    result, lake = _convert(tmp_path, "2022", csv)

    assert (result.converted, result.errors) == (1, [])
    rows = pq.read_table(_parquet(lake)).to_pylist()
    assert {r["data_fundacao"] for r in rows} == {esperado}
    footer = pq.read_metadata(_parquet(lake)).metadata
    assert json.loads(footer.get(b"quantilica.cast_nulls", b"{}")) == {}


def test_data_fundacao_impossivel_derruba_o_ano(tmp_path: Path) -> None:
    csv = make_station_csv(data_fundacao="31/02/00", data_rows=ROWS_NEW)
    result, _ = _convert(tmp_path, "2022", csv)

    assert result.converted == 0
    assert len(result.errors) == 1
    assert "data_fundacao" in str(result.errors[0])


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("07/05/00", dt.date(2000, 5, 7)),
        ("1990-01-01", dt.date(1990, 1, 1)),
        ("31/02/00", None),
        ("", None),
    ],
)
def test_read_metadata_le_a_data_de_fundacao_pelo_contrato(
    texto: str, esperado: dt.date | None
) -> None:
    from inmet_fetcher.reader import read_metadata

    csv = make_station_csv(data_fundacao=texto, data_rows=ROWS_NEW)
    assert read_metadata(csv)["data_fundacao"] == esperado
