"""Contrato de colunas do dataset ``inmet/bdmep``.

O contrato é o TOML ``contratos/bdmep.columns.toml`` empacotado: ele dá os nomes,
os tipos, as unidades e as sentinelas das 26 colunas do Parquet (17 medidas
horárias, o instante da observação e os metadados da estação). É lido por
:func:`contrato` e vale tanto para o conversor do lake quanto para ``read()``.
"""

from __future__ import annotations

from functools import cache
from importlib import resources

try:
    import polars  # noqa: F401  (o extra 'analysis' é o do contrato tipado)
    from quantilica.analytics.schema import DataContract
except ImportError as exc:
    raise ImportError(
        "inmet_fetcher.schema requer o extra 'analysis': "
        "uv add 'inmet-fetcher[analysis]' "
        "--index https://index.quantilica.com/simple/"
    ) from exc

CONTRACTS_PACKAGE = "inmet_fetcher"
CONTRACTS_DIR = "contratos"
CONTRACT_SUFFIX = ".columns.toml"


@cache
def contrato(dataset_id: str) -> DataContract:
    """Contrato de colunas empacotado de ``dataset_id`` (em cache).

    O contrato é ``contratos/<dataset_id>.columns.toml`` dentro do pacote, lido por
    :mod:`importlib.resources` para valer também a partir de uma wheel.

    Raises:
        FileNotFoundError: O dataset não tem contrato empacotado.
        ContratoInvalido: O contrato quebra as regras de um contrato tipado.
    """
    resource = (
        resources.files(CONTRACTS_PACKAGE)
        / CONTRACTS_DIR
        / f"{dataset_id}{CONTRACT_SUFFIX}"
    )
    if not resource.is_file():
        raise FileNotFoundError(
            f"sem contrato de colunas empacotado para {dataset_id!r}"
        )
    return DataContract.from_toml(resource.read_text(encoding="utf-8"))


BDMEP_CONTRACT = contrato("bdmep")
