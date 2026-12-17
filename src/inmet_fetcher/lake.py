"""Convert raw INMET BDMEP ZIP archives into the Hive-partitioned lake.

Each raw annual ZIP lands in ``<lake>/inmet/bdmep/ano=<ano>/<file_key>.parquet``.
Station data is combined as text and typed by the packaged column contract
(``contratos/bdmep.columns.toml``): the Parquet has the contract's names and
types (``quantilica.schema_version`` 2).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

try:
    import polars as pl
    from quantilica.analytics.lake import LakeError, LakeWriter, origin_matches
    from quantilica.core.lake import (
        SCHEMA_VERSION,
        DatasetDescriptor,
        composite_file_key,
        partition_dir,
        partition_types_for,
        select_current,
    )
    from quantilica.core.manifests import read_manifest_sidecar
except ImportError as exc:
    raise ImportError(
        "inmet_fetcher.lake requer o extra 'analysis': "
        "uv add 'inmet-fetcher[analysis]' "
        "--index https://index.quantilica.com/simple/"
    ) from exc

from inmet_fetcher import __version__
from inmet_fetcher.reader import read_zipfile_text
from inmet_fetcher.schema import contrato

logger = logging.getLogger(__name__)

SOURCE_ID = "inmet"
DATASET_ID = "bdmep"
PARTITION_KEYS = ["ano"]
PARTITION_TYPES = partition_types_for(PARTITION_KEYS)

_YEAR = re.compile(r"(?:^|[-_@])(?P<year>(?:19|20)\d{2})(?:[-_@.]|$)")


def _one_line(exc: BaseException, limit: int = 900) -> str:
    """A mensagem de erro em uma linha, para a falha de cast manter coluna e exemplos.

    O motor lista as colunas nas linhas depois da primeira; ficar só com a primeira
    esconderia qual coluna quebrou.
    """
    parts = [line.strip() for line in str(exc).splitlines() if line.strip()]
    text = " ".join(parts) if parts else repr(exc)
    return text if len(text) <= limit else text[: limit - 1] + "…"


@dataclass
class ConvertResult:
    """Counts of a conversion run; ``errors`` holds one message per failure."""

    converted: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)


def year_from_path(path: Path) -> str | None:
    """Extract 4-digit year from filename or parent folder."""
    match = _YEAR.search(path.name)
    if match:
        return match["year"]
    match_parent = _YEAR.search(path.parent.name)
    if match_parent:
        return match_parent["year"]
    return None


def already_in_lake(writer: LakeWriter, path: Path, year: str) -> bool:
    """Whether ``path`` is already in the lake with its current ``sha256``.

    Answers from the raw file alone, so an annual ZIP with hundreds of members
    is never opened. Uses the ``sha256`` of the manifest sidecar when there is
    one; otherwise hashes the file. Always ``False`` with ``force``.
    """
    if writer.force:
        return False
    manifest = read_manifest_sidecar(path)
    if manifest is None or not manifest.sha256:
        return writer.is_current(
            path, partitions={"ano": year}, contract=contrato(DATASET_ID)
        )
    return origin_matches(
        partition_dir(writer.dataset_dir, {"ano": year}),
        composite_file_key(path),
        manifest.sha256,
        layout_version=writer.descriptor.layout_version,
        contract_version=contrato(DATASET_ID).version,
        contract=contrato(DATASET_ID),
    )


class LakeConverter:
    """Converter registered under the ``quantilica.lake`` entry point."""

    source_id = SOURCE_ID

    def datasets(self) -> list[str]:
        """Dataset ids this converter writes to the lake."""
        return [DATASET_ID]

    def convert(
        self,
        input_dir: Path,
        lake_dir: Path,
        *,
        datasets: list[str] | None = None,
        force: bool = False,
    ) -> ConvertResult:
        """Convert raw INMET BDMEP files into ``lake_dir``.

        Args:
            input_dir: Root directory containing raw files.
            lake_dir: Root of the lake.
            datasets: Optional list of dataset ids to convert; None converts all.
            force: Reconvert even if sha256 already matches in the lake.

        Returns:
            ConvertResult: Files converted, skipped, and error messages.
        """
        input_dir = Path(input_dir)
        lake_dir = Path(lake_dir)
        result = ConvertResult()
        if not input_dir.is_dir():
            result.errors.append(f"diretório '{input_dir}' não existe")
            return result

        if datasets and DATASET_ID not in datasets:
            return result

        files = sorted(
            p
            for p in input_dir.rglob("*")
            if p.is_file() and p.suffix.lower() == ".zip"
        )
        # O bruto guarda cada versão carimbada (``bdmep-2026@AAAAMMDD.zip``) e todas
        # mapeiam para o mesmo Parquet: só a vigente é convertida, as anteriores
        # contam como puladas (sem abrir o ZIP).
        vigentes = {
            input_dir / p
            for p in select_current(p.relative_to(input_dir) for p in files)
        }

        writer = LakeWriter(
            lake_dir / SOURCE_ID / DATASET_ID,
            DatasetDescriptor(
                source_id=SOURCE_ID,
                dataset_id=DATASET_ID,
                alias=DATASET_ID,
                partition_keys=PARTITION_KEYS,
                partition_types=PARTITION_TYPES,
                schema_version=SCHEMA_VERSION,
            ),
            force=force,
        )

        for path in files:
            if path not in vigentes:
                result.skipped += 1
                continue
            year = year_from_path(path)
            if not year:
                result.errors.append(
                    f"{path.name}: não foi possível inferir o ano da partição"
                )
                continue

            try:
                # Extrair um ZIP anual custa caro; o bruto já presente no lake
                # com o mesmo sha256 é pulado antes de abri-lo.
                if already_in_lake(writer, path, year):
                    result.skipped += 1
                    continue
                raw_df = read_zipfile_text(path)
                if raw_df.width == 0:
                    # Sem nenhum CSV de estação reconhecido (ZIP vazio ou só com
                    # outros arquivos): gravar um Parquet sem colunas esconderia
                    # o problema do arquivo.
                    raise ValueError(
                        "ZIP sem nenhuma estação reconhecida (vazio ou sem "
                        "CSV de estação)"
                    )
                if raw_df.height == 0:
                    logger.warning(
                        "%s: as estações do ZIP não têm nenhuma observação; "
                        "Parquet gravado vazio",
                        path.name,
                    )
                written = writer.write_polars(
                    raw_df,
                    path,
                    partitions={"ano": year},
                    contract=contrato(DATASET_ID),
                    converter=f"inmet-fetcher {__version__}",
                )
            except (LakeError, OSError, pl.exceptions.PolarsError, Exception) as exc:
                result.errors.append(f"{path.name}: {_one_line(exc)}")
                continue

            if written.status == "skipped":
                result.skipped += 1
            else:
                result.converted += 1

        return result


converter = LakeConverter()
