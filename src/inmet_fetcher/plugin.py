"""Typer plugin for quantilica-cli integration."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from quantilica.cli.sdk import FetcherApp
from quantilica.core.registry import FetcherInfo
from quantilica.core.sync import FreshnessPolicy

from .catalog import GROUP_ALIASES, GROUPS, list_datasets
from .storage import DataRepository

# HEAD de frescor (carimbo do nome do arquivo no ``sync``; checagem de frescor no
# ``check``): orçamento curto, bem menor que o do download (180 s e 5 tentativas
# por padrão no cliente do host, ajustáveis por ``QUANTILICA_HTTP_*``; um valor
# menor no ambiente prevalece). Com a fonte fora do ar, cada URL gastava 5 x 180 s
# no HEAD do ``check`` e o mesmo no ``sync``, mais o download. Agora o HEAD desiste
# em ~1 min e, se nem a conexão se faz, o arquivo falha (no ``sync``) ou sai como
# ``download`` com motivo "fonte inacessível" (no ``check``) sem tentar mais nada.
# No ``check`` o host só é dado como fora do ar depois de confirmado por uma
# segunda sonda, ao menos 30 s depois da primeira (um soluço não derruba o plano).
# O orçamento do download não muda. O host (``quantilica-cli`` >= 0.30.2) aplica
# estes valores em todo HEAD de frescor.
PROBE_TIMEOUT = 30.0
PROBE_ATTEMPTS = 2
PROBE_RETRY_DELAY = 1.0


def path_builder(
    output_dir: Path, entry: dict[str, Any], last_modified: dt.date | None
) -> Path:
    """Build the local file path for a downloaded dataset entry.

    Args:
        output_dir: Base directory where data is stored.
        entry: Dataset entry dictionary containing metadata like year and ext.
        last_modified: Optional last modified date to include in the filename.

    Returns:
        Path to the local file for the dataset.
    """
    return DataRepository(output_dir).path_for_entry(entry, last_modified=last_modified)


fetcher = FetcherApp(
    name="inmet-fetcher",
    help="Dados meteorológicos do INMET-BDMEP.",
    info=FetcherInfo(
        id="inmet",
        nome="INMET - Banco de Dados Meteorológicos (BDMEP)",
        orgao="Instituto Nacional de Meteorologia (INMET)",
        licenca=(
            "Sem licença declarada; dados públicos pela Lei 12.527/2011 (LAI) "
            "e Decreto 8.777/2016"
        ),
        homepage="https://portal.inmet.gov.br/dadoshistoricos",
        cadencia="monthly",
        dominio="agropecuaria",
    ),
    groups_dict=GROUPS,
    aliases_dict=GROUP_ALIASES,
    list_datasets=list_datasets,
    path_builder=path_builder,
    default_output=Path("/data/inmet"),
    freshness_policy=FreshnessPolicy.HEAD_OR_MANIFEST,
    probe_timeout=PROBE_TIMEOUT,
    probe_attempts=PROBE_ATTEMPTS,
    probe_retry_delay=PROBE_RETRY_DELAY,
    probe_fail_fast_on_connect=True,
)


def convert(
    input_dir: Path,
    lake_dir: Path,
    *,
    dataset: list[str] | None = None,
    force: bool = False,
) -> Any:
    """Converte arquivos brutos do INMET para o lake Hive (Parquet)."""
    try:
        from inmet_fetcher import lake
    except ImportError as exc:
        raise ImportError(
            "Conversão para o lake requer o extra 'analysis'. "
            "Instale com: quantilica install inmet --extra analysis"
        ) from exc

    return lake.converter.convert(input_dir, lake_dir, datasets=dataset, force=force)


fetcher.command_convert(convert)
fetcher.command_pipeline(convert)

app = fetcher.app
