"""HEAD de frescor do ``sync`` e do ``check``: orçamento curto e fonte fora do ar."""

from __future__ import annotations

import datetime as dt
import io
import zipfile
from pathlib import Path
from typing import Any

import httpx2
import pytest
from quantilica.core.http import HttpClient
from quantilica.core.retry import RetryError

from inmet_fetcher import plugin
from inmet_fetcher.catalog import list_datasets
from inmet_fetcher.plugin import fetcher

URL = "https://inmet.test/uploads/dadoshistoricos/2026.zip"
ENTRY = {"id": "bdmep-2026", "group": "bdmep", "year": 2026, "url": URL, "ext": "zip"}


def _client(handler: Any, *, timeout: float = 180.0, attempts: int = 5) -> HttpClient:
    return HttpClient(
        timeout=timeout,
        attempts=attempts,
        retry_base_delay=0.0,
        transport=httpx2.MockTransport(handler),
    )


@pytest.fixture(autouse=True)
def _sem_ambiente(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "QUANTILICA_HTTP_TIMEOUT",
        "QUANTILICA_HTTP_ATTEMPTS",
        "QUANTILICA_HTTP_RETRY_DELAY",
    ):
        monkeypatch.delenv(name, raising=False)


def _usar(monkeypatch: pytest.MonkeyPatch, handler: Any, **kwargs: Any) -> None:
    monkeypatch.setattr(fetcher, "client", _client(handler, **kwargs))


def test_orcamento_do_head_e_menor_que_o_do_download() -> None:
    assert plugin.PROBE_TIMEOUT < 180.0
    assert plugin.PROBE_ATTEMPTS < 5


def test_o_host_recebe_o_orcamento_do_head() -> None:
    assert fetcher.probe_timeout == plugin.PROBE_TIMEOUT
    assert fetcher.probe_attempts == plugin.PROBE_ATTEMPTS
    assert fetcher.probe_retry_delay == plugin.PROBE_RETRY_DELAY
    assert fetcher.probe_fail_fast_on_connect is True


@pytest.mark.parametrize("etapa", ["sync", "check"])
def test_head_usa_o_timeout_curto_dentro_do_with(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, etapa: str
) -> None:
    """O timeout efetivo do httpx, já dentro do ``with``, é o da sonda."""
    vistos: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "HEAD"
        vistos.append(dict(request.extensions["timeout"]))
        return httpx2.Response(503)

    _usar(monkeypatch, handler)
    if etapa == "sync":
        fetcher.download_entry(ENTRY, tmp_path, dry_run=True)
    else:
        fetcher.check_entry(ENTRY, tmp_path)
    assert len(vistos) == plugin.PROBE_ATTEMPTS
    assert {v["connect"] for v in vistos} == {plugin.PROBE_TIMEOUT}
    assert {v["read"] for v in vistos} == {plugin.PROBE_TIMEOUT}


def test_valor_menor_do_ambiente_prevalece(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    vistos: list[float] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        vistos.append(request.extensions["timeout"]["connect"])
        return httpx2.Response(503)

    monkeypatch.setenv("QUANTILICA_HTTP_TIMEOUT", "5")
    monkeypatch.setenv("QUANTILICA_HTTP_ATTEMPTS", "1")
    _usar(monkeypatch, handler)
    fetcher.download_entry(ENTRY, tmp_path, dry_run=True)
    fetcher.check_entry(ENTRY, tmp_path)
    assert vistos == [5.0, 5.0]


def test_last_modified_vira_a_data_do_carimbo(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            200, headers={"Last-Modified": "Sat, 31 Oct 2026 12:00:00 GMT"}
        )

    _usar(monkeypatch, handler)
    assert "20261031" in fetcher.download_entry(ENTRY, tmp_path, dry_run=True).name


@pytest.mark.parametrize("status", [404, 500, 503])
def test_status_de_erro_no_head_nao_impede_o_download(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, status: int
) -> None:
    """404/5xx no HEAD: sem data, e o download decide (404 vira pendente/erro)."""
    _usar(monkeypatch, lambda r: httpx2.Response(status))
    nome = fetcher.download_entry(ENTRY, tmp_path, dry_run=True).name
    assert dt.date.today().strftime("%Y%m%d") in nome


def _fora_do_ar(chamadas: list[str]) -> Any:
    def handler(request: httpx2.Request) -> httpx2.Response:
        chamadas.append(request.method)
        raise httpx2.ConnectTimeout("sem conexão", request=request)

    return handler


def _sem_get(chamadas: list[str]) -> list[str]:
    """As requisições que não são GET, na ordem.

    A partir do ``quantilica-core`` 0.39 o ``download_with_manifest`` não aborta
    mais quando só o HEAD de frescor falha de vez: segue para o GET, e o erro que
    vale é o do GET (antes, o HEAD esgotado levantava ``RetryError`` e o GET nem
    saía). Os testes abaixo valem para as duas versões: o que importa é o orçamento
    de HEADs; um GET, se houver, só vem depois deles.
    """
    assert set(chamadas) <= {"HEAD", "GET"}
    return [m for m in chamadas if m != "GET"]


def test_fonte_fora_do_ar_no_sync_head_nao_aborta_e_download_decide(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """No ``sync``, falha de conexão no HEAD do probe não aborta: o download decide."""
    chamadas: list[str] = []
    _usar(monkeypatch, _fora_do_ar(chamadas), attempts=1)

    with pytest.raises(RetryError):
        fetcher.download_entry(ENTRY, tmp_path)
    # 1 HEAD da sonda (limitado por attempts=1) + 1 HEAD do download_with_manifest
    # (+ o GET, que o core >= 0.39 tenta quando o HEAD de frescor esgota)
    assert _sem_get(chamadas) == ["HEAD", "HEAD"]

    # Quando só os HEADs do probe inicial falham mas o transporte responde depois, baixa
    chamadas.clear()

    def _zip_bytes() -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("ok.csv", "a;b\n1;2\n")
        return buf.getvalue()

    zip_payload = _zip_bytes()

    def _head_probe_falha_download_ok(request: httpx2.Request) -> httpx2.Response:
        chamadas.append(request.method)
        if request.method == "HEAD" and len(chamadas) <= plugin.PROBE_ATTEMPTS:
            raise httpx2.ConnectTimeout("soluço no HEAD", request=request)
        return httpx2.Response(
            200,
            content=zip_payload,
            headers={"Content-Length": str(len(zip_payload))},
        )

    _usar(monkeypatch, _head_probe_falha_download_ok, attempts=2)
    saved = fetcher.download_entry(ENTRY, tmp_path)
    assert saved.read_bytes() == zip_payload
    assert chamadas[: plugin.PROBE_ATTEMPTS] == ["HEAD"] * plugin.PROBE_ATTEMPTS
    assert "GET" in chamadas

    # Em ``download_datasets`` com fonte fora do ar, o item vira erro sem abortar lote
    chamadas.clear()
    _usar(monkeypatch, _fora_do_ar(chamadas), attempts=1)
    done, total, errors = fetcher.download_datasets([ENTRY], tmp_path, workers=1)
    assert (done, total) == (0, 1)
    assert [e[0] for e in errors] == ["bdmep-2026"]
    assert _sem_get(chamadas) == ["HEAD", "HEAD"]


def test_fonte_fora_do_ar_o_check_termina_curto_e_o_sync_do_plano_acusa(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """27 URLs, fonte fora do ar: o ``check`` gasta duas sondas, não 27."""
    chamadas: list[str] = []
    relogio = {"agora": 0.0}
    fora = _fora_do_ar(chamadas)

    def handler(request: httpx2.Request) -> httpx2.Response:
        try:
            return fora(request)
        finally:
            # cada chamada "custa" metade do timeout da sonda (2 tentativas = 30 s)
            relogio["agora"] += plugin.PROBE_TIMEOUT / plugin.PROBE_ATTEMPTS

    _usar(monkeypatch, handler)
    monkeypatch.setattr(fetcher, "_clock", lambda: relogio["agora"])
    entries = list_datasets("bdmep", today=dt.date(2026, 11, 28))
    assert len(entries) == 27

    plano = fetcher.check_datasets(entries, tmp_path, workers=1)
    assert len(plano.items) == 27
    assert {i.action for i in plano.items} == {"download"}
    assert all(
        i.reason.startswith("metadata-unavailable: fonte inacessível")
        for i in plano.items
    )
    # a 1a sonda deixa o host sob suspeita, a 2a (30 s depois) confirma; as outras
    # 25 não sondam
    assert chamadas == ["HEAD"] * (2 * plugin.PROBE_ATTEMPTS)

    # no sync do plano, cada item tenta a sonda e depois falha no download
    chamadas.clear()
    _usar(monkeypatch, fora, attempts=1)
    a_baixar = [fetcher.entry_from_plan(dict(i.entry)) for i in plano.items[:2]]
    done, total, errors = fetcher.download_datasets(a_baixar, tmp_path, workers=1)
    assert (done, total, len(errors)) == (0, 2, 2)
    assert _sem_get(chamadas) == ["HEAD"] * 4


def test_soluco_de_conexao_nao_derruba_o_check(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Só a 1a sonda não conecta: as demais URLs recebem veredito de verdade."""
    chamadas: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        chamadas.append(request.method)
        if len(chamadas) <= plugin.PROBE_ATTEMPTS:
            raise httpx2.ConnectError("soluço", request=request)
        return httpx2.Response(200, headers={"Content-Length": "10"})

    _usar(monkeypatch, handler)
    entries = list_datasets("bdmep", today=dt.date(2026, 11, 28))[:5]
    plano = fetcher.check_datasets(entries, tmp_path, workers=1)
    assert plano.items[0].reason.startswith("metadata-unavailable")
    assert [i.reason for i in plano.items[1:]] == ["not-present"] * 4
