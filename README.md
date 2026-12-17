# inmet-fetcher

![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg?style=flat-square) ![Python](https://img.shields.io/badge/python-3.12+-blue.svg?style=flat-square)

O **inmet-fetcher** é um pacote do ecossistema Quantilica para acessar dados históricos do **BDMEP (Banco de Dados Meteorológicos para Ensino e Pesquisa)** do INMET. Automatiza o download de arquivos ZIP por ano, trata codificações, limpa cabeçalhos e padroniza dados em formato estruturado.

> 📚 **Documentação Completa:** Consulte a documentação oficial do ecossistema em [https://docs.quantilica.com](https://docs.quantilica.com).

---

## Funcionalidades

- **Download paralelo**: Baixe múltiplos anos simultaneamente com `--workers N`
- **Leitura estrita**: Latin-1 decodificado explicitamente, colunas mapeadas pelo nome do cabeçalho (não pela posição), valores ausentes (`-9999` ou campo vazio) viram nulo e qualquer outro valor não numérico levanta `ValueError`
- **Dois layouts**: até 2018 (`AAAA-MM-DD`, `HH:MM`, `-9999`) e a partir de 2019 (`AAAA/MM/DD`, `HHMM UTC`, campo vazio); vírgula decimal sem zero à esquerda (`,2`) lida como `0.2`
- **Datas em UTC**: `data` + `hora` viram `data_hora_observacao` (`Datetime` com fuso UTC, como diz o cabeçalho do INMET)
- **Sem horas repetidas**: só a versão mais recente de cada ano é lida, e só o recorte que termina por último quando o ZIP traz dois por estação (ex.: 2026)
- **Colunas em snake_case**: nomes descritivos e padronizados (`sigla_uf`, `nome_estacao`, `precipitacao_total`...), definidos pelo contrato de colunas
- **Metadados por estação**: Lat, Lon, Altitude, UF, Código WMO incluídos
- **Filtros na leitura**: Por UF, estação, intervalo de datas
- **Exportação**: Parquet tipado pelo contrato de colunas `contratos/bdmep.columns.toml` (nomes, tipos, unidades e sentinelas em um arquivo só)

---

## Instalação

```bash
# Via CLI unificada (somente coleta)
quantilica install inmet

# Com suporte a leitura, DataFrames e conversão para o lake (Polars / quantilica-analytics)
quantilica install inmet --extra analysis

# Ou como biblioteca no seu projeto
uv add inmet-fetcher --index https://index.quantilica.com/simple/
uv add 'inmet-fetcher[analysis]' --index https://index.quantilica.com/simple/
```

---

## CLI

O pacote integra-se à CLI unificada (`quantilica inmet`) e também instala o binário `inmet-fetcher` (que exige o host `quantilica-cli` instalado). Estão disponíveis cinco subcomandos: `sync`, `check`, `list`, `convert` e `pipeline`. O diretório de saída padrão é `/data/inmet`.

### `sync` — Baixar dados

```bash
# Baixar o grupo bdmep (dados das estações do INMET-BDMEP)
quantilica inmet sync bdmep -o ./dados

# Sincronizar com 8 downloads paralelos
inmet-fetcher sync bdmep -o ./dados --workers 8

# Sem argumentos de grupo, sincroniza todos os grupos disponíveis
quantilica inmet sync -o ./dados

# Listar arquivos sem baixar
quantilica inmet sync bdmep -o ./dados --dry-run
```

### `list` e `check` — Inspecionar grupos e verificar atualizações

```bash
# Listar grupos disponíveis
quantilica inmet list

# Verificar arquivos pendentes ou desatualizados em relação à fonte
quantilica inmet check bdmep -o ./dados
```

### `convert` e `pipeline` — Exportar para o lake Parquet

A conversão para Parquet particionado por ano (`ano=<ano>`) requer o extra `analysis`:

```bash
# Converter arquivos ZIP brutos para o lake Hive
quantilica inmet convert -i ./dados --lake ./lake

# Baixar e converter em sequência
quantilica inmet pipeline bdmep -o ./dados --lake ./lake
```

Para leitura filtrada por UF, estação ou período em memória e consulta ao catálogo de estações, utilize a API Python (`inmet.read(...)` e `inmet.read_stations(...)`) abaixo.

---

## API Python

A leitura requer o extra `analysis` (Polars). O download é feito pela CLI
(`inmet-fetcher sync`).

```python
from pathlib import Path

import polars as pl

import inmet_fetcher as inmet

data_dir = Path("./dados")

# Ler com filtros (datas sem fuso são tratadas como UTC)
df = inmet.read(
    data_dir,
    years=[2022, 2023],
    uf=["SP", "RJ", "MG"],
    start="2022-06-01",
    end="2023-05-31",
)

# Temperatura média por estado
print(df.group_by("sigla_uf").agg(pl.col("temperatura_ar").mean()))

# Catálogo de estações
estacoes = inmet.read_stations(data_dir)
print(estacoes.select("codigo_wmo", "nome_estacao", "sigla_uf", "latitude", "longitude"))
```

---

## Colunas Disponíveis

| Coluna | Descrição |
| :--- | :--- |
| `codigo_wmo` | Código WMO da Estação (texto) |
| `nome_estacao` | Nome da Estação |
| `sigla_uf` | Unidade Federativa |
| `sigla_regiao` | Região geográfica da estação |
| `latitude` | Latitude da Estação (graus decimais) |
| `longitude` | Longitude da Estação (graus decimais) |
| `altitude` | Altitude (m) |
| `data_fundacao` | Data de fundação da estação (`Date`) |
| `data_hora_observacao` | Data e hora em UTC (`Datetime`, fuso UTC) |
| `precipitacao_total` | Precipitação Total (mm) |
| `pressao_atmosferica` | Pressão ao Nível da Estação (mB) |
| `pressao_atmosferica_maxima` | Pressão Máxima (mB) |
| `pressao_atmosferica_minima` | Pressão Mínima (mB) |
| `radiacao_global` | Radiação Global (kJ/m²) |
| `temperatura_ar` | Temperatura Bulbo Seco (°C) |
| `temperatura_orvalho` | Temperatura Ponto de Orvalho (°C) |
| `temperatura_maxima` | Temperatura Máxima (°C) |
| `temperatura_minima` | Temperatura Mínima (°C) |
| `temperatura_orvalho_maxima` | Temperatura Máxima do Ponto de Orvalho (°C) |
| `temperatura_orvalho_minima` | Temperatura Mínima do Ponto de Orvalho (°C) |
| `umidade_relativa_maxima` | Umidade Relativa Máxima do Ar (%) |
| `umidade_relativa_minima` | Umidade Relativa Mínima do Ar (%) |
| `umidade_relativa` | Umidade Relativa do Ar (%) |
| `vento_direcao` | Direção do Vento (°) |
| `vento_rajada_maxima` | Rajada Máxima (m/s) |
| `vento_velocidade` | Velocidade do Vento (m/s) |

### Contrato de colunas

O dataset `bdmep` tem um contrato de colunas, o arquivo `contratos/bdmep.columns.toml` empacotado com o fetcher. Ele é a fonte única de nomes e tipos: diz o nome da coluna no lake, o nome dela na fonte, o tipo, as sentinelas que viram nulo (`-9999` nas medidas; `F` e `NULL` na altitude) e a descrição e a unidade que alimentam a documentação. O conversor o lê por `inmet_fetcher.lake.contrato("bdmep")` (a leitura em Python, `inmet.read()`, usa o mesmo contrato, então devolve os mesmos nomes e tipos) e o rodapé de cada Parquet registra `quantilica.schema_version`, a versão e o SHA-256 do contrato.

- Uma coluna do CSV que o contrato não declara, um rótulo de metadado fora do esperado ou um valor que não é número (nem o marcador de ausente) **faz a conversão do ano falhar**, com a coluna e exemplos na mensagem.
- Mudar o contrato (versão ou conteúdo) faz o próximo `convert` reconverter os arquivos, sem `--force`.

---

## Fonte de Dados

Dados obtidos do portal do **Instituto Nacional de Meteorologia (INMET)**: [https://portal.inmet.gov.br/dadoshistoricos](https://portal.inmet.gov.br/dadoshistoricos)

> Use e atribua crédito ao INMET em pesquisas e aplicações.

---

## Documentação dos dados

O que o dataset contém, de onde vem, como chega ao lake e os cuidados de uso: [docs/README.md](docs/README.md).

## Desenvolvimento

```bash
git clone https://github.com/Quantilica/inmet-fetcher.git
cd inmet-fetcher
uv sync --dev
uv run pytest
```

## Licença

MIT — veja [LICENSE](LICENSE).
