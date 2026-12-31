"""O pacote importa sem o extra ``analysis``."""

from __future__ import annotations

import importlib
import sys

import pytest

_PKG = "inmet_fetcher"


def _pkg_modules() -> dict[str, object]:
    """Snapshot dos módulos do pacote presentes em sys.modules."""
    return {
        name: mod
        for name, mod in sys.modules.items()
        if name == _PKG or name.startswith(_PKG + ".")
    }


@pytest.fixture
def _no_analysis():
    """Bloquear ``polars``/``quantilica.analytics`` e restaurar os módulos ao final."""
    blocked = ["polars", "quantilica.analytics"]
    saved_blocked = {key: sys.modules.get(key) for key in blocked}
    saved_pkg = _pkg_modules()
    for key in blocked:
        sys.modules[key] = None
    for name in [n for n in sys.modules if n == _PKG or n.startswith(_PKG + ".")]:
        del sys.modules[name]
    mod = importlib.import_module(_PKG)
    yield mod
    for key, saved in saved_blocked.items():
        if saved is None:
            sys.modules.pop(key, None)
        else:
            sys.modules[key] = saved
    sys.modules.update(saved_pkg)
    if _PKG in saved_pkg:
        importlib.reload(sys.modules[_PKG])


def test_import_inmet_sem_polars(_no_analysis) -> None:
    """import inmet_fetcher funciona sem polars/analysis (extra opcional)."""
    import inmet_fetcher

    assert inmet_fetcher._HAS_ANALYSIS is False
    assert inmet_fetcher.read is None
    assert inmet_fetcher.read_stations is None
    assert inmet_fetcher.BDMEP_CONTRACT is None
