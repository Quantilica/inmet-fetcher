"""Catálogo do INMET: o grupo BDMEP e a série anual de ZIPs.

O catálogo é estático (um grupo, ``bdmep``) e a lista de anos vai de 2000 ao ano
corrente. Os testes travam a estrutura e a cobertura, sem rede; a marca de ano
pendente tem teste próprio.
"""

from __future__ import annotations

import datetime as dt

from inmet_fetcher.catalog import GROUP_ALIASES, GROUPS, list_datasets

_TODAY = dt.date(2026, 12, 9)


def test_groups_declarados_com_nome() -> None:
    for key, info in GROUPS.items():
        assert info["name"], f"{key}: grupo sem nome"
    assert set(GROUPS) == {"bdmep"}


def test_apelidos_apontam_para_grupos_conhecidos() -> None:
    for alias, destinos in GROUP_ALIASES.items():
        assert destinos, f"{alias}: apelido vazio"
        assert set(destinos) <= set(GROUPS)


def test_list_datasets_cobre_de_2000_ao_ano_corrente() -> None:
    entradas = list_datasets(today=_TODAY)
    assert [e["year"] for e in entradas] == list(range(2000, 2027))


def test_entradas_tem_id_url_e_ext() -> None:
    for entry in list_datasets(today=_TODAY):
        assert entry["id"] == f"bdmep-{entry['year']}"
        assert entry["group"] == "bdmep"
        assert entry["url"].endswith(f"/{entry['year']}.zip")
        assert entry["url"].startswith("https://")
        assert entry["ext"] == "zip"


def test_ids_sao_unicos() -> None:
    ids = [e["id"] for e in list_datasets(today=_TODAY)]
    assert len(ids) == len(set(ids))


def test_grupo_conhecido_filtra_e_desconhecido_e_vazio() -> None:
    assert list_datasets("bdmep", today=_TODAY) == list_datasets(today=_TODAY)
    assert list_datasets("outro", today=_TODAY) == []
