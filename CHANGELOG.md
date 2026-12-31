# Changelog

Todas as mudanças notáveis deste projeto serão documentadas neste arquivo.

O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
e este projeto adere ao [Semantic Versioning](https://semver.org/lang/pt-BR/).

## [Não lançado]

### Alterado

- **O que era cópia local passa a vir do `quantilica-core` e do `quantilica-analytics` (kit do fetcher).** `cli.py` usa `load_host_app`/`standalone_main`; o `convert` do plugin vem de `lazy_lake_convert`; `contrato()` e a mensagem de erro em uma linha usam `load_packaged_contract` e `one_line` do `quantilica-analytics`; o `ConvertResult` local dá lugar ao de `quantilica.analytics.lake`. Os testes de molde (identidade, CLI autônoma, `convert` sem o extra e documentação) viram uma classe de `quantilica.core.testing`; o que é próprio da fonte continua nos testes daqui. Nada muda na saída dos comandos; a CLI autônoma deixa de alterar `sys.argv` (no Windows, com `quantilica-core` até a 0.44.0, ela também deixa de expandir `~`, variáveis de ambiente e curingas nos argumentos). Os pisos sobem para `quantilica-core>=0.40.0` e `quantilica-analytics>=0.25.0`.

## [0.9.0] - 2026-12-28

### Adicionado

- **Contrato de colunas** (`src/inmet_fetcher/contratos/bdmep.columns.toml`, empacotado com o fetcher e lido por `inmet_fetcher.lake.contrato()`): nomes descritivos, nome na fonte, tipo, formato, sentinelas, descrição e unidade de cada uma das 26 colunas. A tabela Variáveis da página em `docs/datasets/` passa a derivar dele.
- Teste do catálogo (`GROUPS` e a série anual de `list_datasets`), sem rede.

### Alterado

- **BREAKING (para quem lê o lake e para quem usa `read()`): os nomes de colunas mudam** (`contract_version` 2, `quantilica.schema_version` 2); os valores numéricos e os instantes não mudam. `uf` → `sigla_uf`, `regiao` → `sigla_regiao`, `estacao` → `nome_estacao`, `data_hora` → `data_hora_observacao`, `precipitacao` → `precipitacao_total`, `radiacao` → `radiacao_global`, `vento_rajada` → `vento_rajada_maxima`. `data_fundacao` passa de `timestamp` (sempre à meia-noite) para `date`. As demais colunas mantêm o nome. As colunas passam a sair na ordem do contrato (estação, instante, medidas). Um lake gerado por versões anteriores precisa ser reconstruído (`convert --force` não basta: misturaria colunas antigas e novas).
- `read()`, `read_zipfile()`, `read_station_data()` e `read_metadata()` devolvem os nomes e os tipos do contrato (mesma mudança acima); um valor que não é número continua levantando `ValueError`, agora com a mensagem do motor de conversão (coluna, contagem e exemplos). `BDMEP_CONTRACT` passa a ser o contrato lido do TOML.
- A `altitude` com o texto `F` ou `NULL` (que a fonte escreve em alguns arquivos) é declarada como nula no contrato, em vez de ficar nula por falha silenciosa de conversão.
- O leitor passa a entregar texto ao conversor (`read_zipfile_text`): `Data` e `Hora UTC` viram um instante ISO e a data de fundação com ano de dois dígitos é normalizada; os tipos vêm do contrato. Um rótulo de metadado que não é o esperado na posição falha a conversão (antes, o metadado era lido só pela posição).
- O extra `analysis` passa a depender de um `quantilica-analytics` (e de um `quantilica-core`) com contrato de colunas tipado (`DataContract.from_toml`, `SCHEMA_VERSION`): os pisos são `quantilica-analytics>=0.24.0` e `quantilica-core>=0.38.0`.
- A mensagem de erro de conversão de um arquivo passa a ter todas as linhas do erro do motor (antes, só a primeira), para que a coluna que falhou apareça.
- **`data_fundacao` passa a ser lida pelo contrato, inclusive com o ano de dois dígitos.** A data de fundação da estação (`DD/MM/AA` desde o ZIP de 2019, `AAAA-MM-DD` antes) deixa de ser normalizada para ISO pelo leitor: o contrato declara `formato = ["ymd", "dmy", "dmy2"]` com `pivo_ano = 69` (00 a 68 valem 2000 a 2068; 69 a 99, 1969 a 1999, a mesma regra de antes). O resultado no Parquet é o mesmo, e uma data impossível (`31/02/00`) continua derrubando o ano; `read_metadata()` devolve `None` para ela, como antes. `contract_version` do `bdmep` sobe para 3, o que reconverte o dataset sem `--force`. Requer um `quantilica-analytics` com o formato `dmy2` e `pivo_ano` (0.24.0).
- Pisos de dependência: `quantilica-analytics` do extra `analysis` sobe de 0.5.0 para 0.24.0 (contrato de colunas tipado, `origin_matches`, `LakeWriter`, formato de data `dmy2`), `quantilica-core` sobe de 0.19.0 para 0.38.0 e, no grupo `dev`, `quantilica-cli` sobe de 0.30.2 para 0.33.0 (a partir dela o HEAD de frescor sem conexão deixa de derrubar o download no `sync`). A suíte passa com as menores versões permitidas.
- O índice próprio do pacote passa a vir antes do PyPI na resolução do `uv`: o que o índice hospeda vem só dele (um homônimo registrado no PyPI não é escolhido) e o que ele não hospeda cai no PyPI.
- Publicação: a tag precisa ser a versão do `pyproject.toml` e a suíte (matriz completa, `pyright` bloqueante) tem de passar antes de compilar e publicar; o build atesta a procedência (SLSA) de wheel e sdist e publica o `METADATA` do wheel (PEP 658).
- CI: a suíte chama o workflow de testes compartilhado, com Python 3.14 na matriz e `pyright` bloqueante; o `ruff` ganha teto de complexidade (o código que já passava do limite fica listado e a lista só diminui); os hooks de `pre-commit` e `pre-push` usam o `ruff` já instalado, sem `uv run`.
- README atualizado (instalação, CLI e API).

## [0.8.1] - 2026-11-28

### Corrigido

- `check`: o HEAD de frescor do `check` (o modo de plano) usava o orçamento cheio do host (5 tentativas de 180 s por URL), então com a fonte fora do ar a fase de `check` levava muito mais de uma hora. Agora o `check` também usa o orçamento curto do HEAD (`PROBE_TIMEOUT` = 30 s, `PROBE_ATTEMPTS` = 2, `PROBE_RETRY_DELAY` = 1 s; um valor menor em `QUANTILICA_HTTP_*` prevalece). Se nem a conexão se estabelece, o item sai `download` com motivo `metadata-unavailable: fonte inacessível (...)`. O host só é dado como fora do ar no `check` depois de confirmado por uma segunda sonda que começou depois da primeira falha e pelo menos o timeout da sonda depois do início da que abriu a suspeita (um soluço curto de rede não condena a fonte); a partir daí, nessa execução, as demais URLs falham na hora. Com a fonte fora do ar o `check` gasta cerca de duas rodadas do orçamento da sonda por thread, e o `sync --from-plan` seguinte acusa cada arquivo como erro, sem tentar o download. O orçamento do download não muda.

### Alterado

- O orçamento do HEAD passa a ser declarado no construtor do `FetcherApp` (`probe_timeout`, `probe_attempts`, `probe_retry_delay`, `probe_fail_fast_on_connect`) e aplicado pelo host em todo HEAD de frescor, no `sync` e no `check`; a sobrescrita do método privado `_safe_head_date` e o cliente próprio do plugin saem. O comportamento do `sync` da 0.8.0 se mantém. Requer `quantilica-cli>=0.30.2` como host (o piso do grupo `dev` sobe de 0.30.0 para 0.30.2).

## [0.8.0] - 2026-11-28

### Corrigido

- `catalog`: em 1º de janeiro o catálogo gerava `2027.zip`, que dá 404 até o INMET publicar o primeiro fechamento do ano, e o `sync` saía 3 todo dia. A entrada do ano corrente passa a levar `pending_publication` durante 90 dias desde 1º de janeiro (`PENDING_GRACE_DAYS`, estimativa: o ZIP do ano só existe depois do primeiro fechamento de mês, no fim de janeiro, e é republicado cerca de uma semana depois de cada corte); o `sync` do host trata o 404 dela como "ainda não publicado" (pulada, sem erro; no `check`, motivo `pending-publication`). Passada a folga, o 404 volta a ser erro. Anos fechados nunca levam a marca.
- `lake`: ZIP vazio, ou sem nenhum CSV de estação reconhecido, deixa de gravar um Parquet sem colunas com `errors=0`: vira erro do arquivo no `ConvertResult` ("ZIP sem nenhuma estação reconhecida"), o `convert` sai 1 e os demais anos seguem. Estações sem nenhuma observação gravam o Parquet e registram aviso.
- `lake`: o contrato `BDMEP_CONTRACT` passa ao escritor (`write_polars(contract=...)`): o esquema é validado antes de gravar e o Parquet registra a versão do contrato no rodapé. Os dados e as colunas não mudam, mas, por causa do rodapé novo, **o primeiro `convert` depois da atualização reconverte cada ZIP uma vez**.
- `sync`: com a fonte fora do ar, o HEAD de frescor (carimbo do nome do arquivo) gastava o orçamento inteiro do download (5 tentativas de até 180 s) e o download repetia o gasto. O HEAD do `sync` passa a usar o cliente padrão do host com orçamento próprio e curto (`PROBE_TIMEOUT` = 30 s, `PROBE_ATTEMPTS` = 2, `PROBE_RETRY_DELAY` = 1 s; um valor menor fixado em `QUANTILICA_HTTP_*` prevalece) e, se nem a conexão se estabelece (`ConnectTimeout`/`ConnectError`), o arquivo falha na hora com a mensagem "fonte inacessível" (erro do `--summary-json`), sem tentar o download. Falhas do HEAD que não são de conexão (status de erro, resposta lenta, servidor sem HEAD, conexão reiniciada) continuam sem impedir o download. O orçamento do download não muda.
- **Limite desta correção:** a falha rápida vale só para o `sync`. O `check` (o modo de plano) continua usando o HEAD do host com o orçamento cheio (180 s e 5 tentativas) e, com a fonte fora do ar, segue levando muito tempo; a proteção contra uma coleta presa é o limite de tempo do job. Encurtar o `check` depende de um parâmetro no host (orçamento do HEAD por fetcher); veja a 0.8.1.

### Alterado

- Requer `quantilica-cli>=0.30.0` como host (reconhece `pending_publication`).

## [0.7.1] - 2026-11-25

### Alterado
- Infraestrutura de CI e de repositório alinhada ao template de fetchers da Quantilica (`fetcher-template`): workflows `public-hygiene` e `publish`, `dependabot.yml`, `.gitignore` e `pytest` com `pythonpath = ["src"]`. O `.copier-answers.yml` passa a registrar as respostas do template, para receber as melhorias dele por `copier update`.

### Adicionado
- Testes: identidade do registro conferida.

### Corrigido
- **O conversor abre só a versão vigente de cada ZIP.** O bruto guarda cada versão carimbada (`bdmep-AAAA@AAAAMMDD.zip`) e todas viram o mesmo Parquet; o `convert` as extraía todas, em ordem de nome, e o resultado só saía certo porque a mais nova era gravada por último. Agora escolhe a vigente por `quantilica.core.lake.select_current` antes de abrir qualquer ZIP: as anteriores contam em `skipped`, a segunda rodada não reconverte nada e uma versão nova converte só ela, substituindo o Parquet anterior sem duplicar linhas. (O conversor não tem `inventory()`; a auditoria já escolhe a vigente por conta própria.)
- CI: o pyproject declara o PyPI antes do índice Quantilica (`[[tool.uv.index]]`), e o workflow perde `--index` e `--index-strategy`. Com a estratégia padrão `first-index`, o `uv sync` só consulta o índice para o que não está no PyPI (`quantilica-analytics`) e deixa de receber o 503 intermitente que o GitHub Pages devolve a caminhos inexistentes.

## [0.7.0] - 2026-11-14

### Adicionado
- O fetcher declara os fatos da fonte (`FetcherInfo`: id canônico, apelidos, órgão, licença, página e cadência) para o registro de fetchers da Quantilica.

### Alterado
- Requer `quantilica-core>=0.19.0` (e `quantilica-cli>=0.17.0` como host).
- `FetcherInfo.licenca` passa a declarar a licença da fonte: Sem licença declarada; dados públicos pela Lei 12.527/2011 (LAI) e Decreto 8.777/2016.

## [0.6.3] - 2026-11-09

### Adicionado
- Documentação dos dados em `docs/`: página da fonte, página do dataset `bdmep` com dicionário de todas as variáveis e esquema de referência do lake, verificados por `tests/test_docs.py`.

### Alterado
- A chave do arquivo bruto no lake passa a ser montada com `composite_file_key` do `quantilica-core` (nome do arquivo e, quando houver, o membro do ZIP), sem mudar as partições.

### Removido
- Módulo `inmet_fetcher.writer` e a função `write_to_parquet`: a conversão para Parquet é feita pelo comando `convert` (lake particionado por ano), que já substituía esse caminho. Os arquivos já gravados no lake não mudam de nome nem de formato.

## [0.6.2] - 2026-11-04

### Corrigido
- Sem o extra `analysis`, o comando `convert` termina com código 1 e a instrução de instalação (`quantilica install inmet --extra analysis`), sem traceback.

### Alterado
- O diretório de saída padrão (`/data/inmet`) passa a ser declarado explicitamente no plugin; o valor não muda.

## [0.6.1] - 2026-11-04

### Corrigido
- Política de frescor volta a F1 (`HEAD_OR_MANIFEST`): `REMOTE_ONLY` (F3, para fontes sem validadores) causava re-download diário de fontes com Last-Modified/ETag, porque descartava o Last-Modified e o nome do arquivo caía em `@hoje`.
- A conversão para o lake não abre mais o ZIP anual de um arquivo que já está no
  lake com o mesmo conteúdo: a verificação é feita pelo hash do arquivo (do
  manifesto, quando existe) antes da extração. Uma segunda execução sem
  mudanças deixa de extrair centenas de arquivos por ano e termina em segundos.

### Alterado
- Exige `quantilica-core>=0.16.0`.

## [0.6.0] - 2026-10-27

### Adicionado
- Módulo `inmet_fetcher.lake` e entry point `quantilica.lake`: conversão direta dos arquivos ZIP anuais do INMET-BDMEP para o lake Parquet com particionamento Hive (`ano=`).
- Comandos CLI `convert` e `pipeline` integrados via SDK do `FetcherApp`, com suporte a `--lake`, `--dataset` e `--force`.
- Extra `analysis` atualizado para `quantilica-analytics>=0.5.0`.
- Dependência de base `quantilica-core` atualizada para `>=0.13.0` para conformidade com o contrato de layout Hive.

## [0.5.1] - 2026-10-20

### Corrigido
- Sem o extra `analysis`, importar `inmet_fetcher.reader`, `inmet_fetcher.schema`
  ou `inmet_fetcher.writer` levanta `ImportError` com a instrução de instalação
  (`uv add 'inmet-fetcher[analysis]' --index https://index.quantilica.com/simple/`)
  em vez de `ModuleNotFoundError` cru de `polars`/`quantilica.analytics`.

## [0.5.0] - 2026-10-20

### Corrigido
- O leitor não lia os arquivos reais do INMET (os testes passavam com fixtures
  sintéticas):
  - Latin-1 decodificado explicitamente; antes, lido de um `ZipExtFile`, o
    encoding era ignorado e 6 das 17 medidas perdiam o nome.
  - Todos os campos lidos como texto e convertidos depois; antes, o tipo era
    inferido em 100 linhas e `,2` (vírgula sem zero) derrubava a leitura.
  - Colunas mapeadas pelo nome do cabeçalho, não pela posição; cabeçalho
    desconhecido, coluna faltando ou repetida levantam `ValueError`.
  - Conversão estrita: valor que não é número nem marca de ausente (`-9999`,
    vazio) levanta `ValueError` em vez de virar nulo.
- ZIP com dois recortes da mesma estação (2026: até 31/08 e até 30/09): só o
  que termina por último é lido; antes os dois eram concatenados.
- `find_zipfiles()`/`read()` leem só a versão mais recente de cada ano
  (`latest_only=True`); antes, todas as versões guardadas na pasta eram
  concatenadas, repetindo horas.
- `read_zipfile()` levanta `ValueError` se sobrar par (estação, hora) repetido.
- README: removidos `inmet.fetch()` e `--engine pandas`, que não existem.

### Alterado
- **Incompatível:** `data_hora` passa a ter fuso UTC (`Datetime(time_zone="UTC")`),
  como diz o cabeçalho dos arquivos; `start`/`end` sem fuso são tratados como UTC.
- `read_station_data()`/`read_zipfile()` aceitam `drop_empty=False` para manter as
  horas em que todas as medidas estão ausentes.
- Extra `analysis` inclui `tzdata` no Windows (base de fusos para o UTC).

### Adicionado
- Testes com o início de dois arquivos reais (layout até 2018 e a partir de 2019).

## [0.4.3] - 2026-10-20

### Corrigido
- `pyproject.toml`: extra `analysis` declara `polars>=1.0.0` e `quantilica-analytics>=0.4.0` explicitamente.
  - Dependência `tqdm>=4.66` declarada explicitamente.
  - `src/inmet_fetcher/py.typed` esvaziado conforme PEP 561.

### Alterado
- `cli.py` protege o import do plugin; sem o host a CLI standalone sai com código 1 e orienta `quantilica install inmet`.

## [0.4.2] - 2026-10-02

### Corrigido
- Remoção da diretiva legada `[tool.hatch.metadata] allow-direct-references = true` em `pyproject.toml` para conformidade estrita com o padrão de publicação PEP 503.

## [0.4.1] - 2026-08-31
### Corrigido
- Quitação de dívida de lint (E501/docstrings longas) herdada dos sweeps de
  documentação de 2026-08-14; nenhum comportamento alterado.

## [0.4.0] - 2026-08-07
### Alterado
- Refatoração arquitetural: Remoção de dependências (`quantilica-cli` e `quantilica-catalog`) e limpeza de imports. Os fetchers agora são pacotes de extração puros, dependendo estritamente do `quantilica-core`.

## [0.2.1] - 2026-05-19

Primeira entrada em formato Keep a Changelog; documenta o estado do pacote nesta
versão.

### Adicionado

- Download paralelo de dados do BDMEP/INMET por ano (`--workers N`), com
  tratamento de codificação `latin-1` e limpeza de cabeçalhos inconsistentes.
- Padronização de colunas em snake_case, combinação de `data` + `hora` em
  `datetime`, tratamento de nulos (`-9999`) e metadados por estação (lat, lon,
  altitude, UF, código WMO).
- CLI `inmet-fetcher` com os subcomandos `sync`, `read` e `stations`; exportação
  para Parquet, CSV ou JSON (pandas e polars).

**Histórico anterior.**

Versões `v0.1.0`/`v0.1.0.1` (2022-08-30) antecedem a adoção deste changelog e
estão registradas nas tags do repositório.
