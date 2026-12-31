"""Contrato de colunas do dataset ``inmet/bdmep``.

O contrato é o TOML ``contratos/bdmep.columns.toml`` empacotado: ele dá os nomes,
os tipos, as unidades e as sentinelas das 26 colunas do Parquet (17 medidas
horárias, o instante da observação e os metadados da estação). É lido por
:func:`contrato` e vale tanto para o conversor do lake quanto para ``read()``.
"""

from __future__ import annotations

try:
    import polars  # noqa: F401  (o extra 'analysis' é o do contrato tipado)
    from quantilica.analytics.lake_comum import load_packaged_contract
    from quantilica.analytics.schema import DataContract
except ImportError as exc:
    raise ImportError(
        "inmet_fetcher.schema requer o extra 'analysis': "
        "uv add 'inmet-fetcher[analysis]' "
        "--index https://index.quantilica.com/simple/"
    ) from exc

CONTRACTS_PACKAGE = "inmet_fetcher"


def contrato(dataset_id: str) -> DataContract:
    """Contrato de colunas empacotado de ``dataset_id`` (em cache).

    O contrato é ``contratos/<dataset_id>.columns.toml`` dentro do pacote, lido por
    :mod:`importlib.resources` para valer também a partir de uma wheel.

    Raises:
        FileNotFoundError: O dataset não tem contrato empacotado.
        ContratoInvalido: O contrato quebra as regras de um contrato tipado.
    """
    return load_packaged_contract(CONTRACTS_PACKAGE, dataset_id)


BDMEP_CONTRACT = contrato("bdmep")
