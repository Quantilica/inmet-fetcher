---
dataset:
  id: bdmep
  fonte: inmet
  titulo: Dados históricos horários das estações automáticas (BDMEP)
  resumo: Observações meteorológicas horárias das estações automáticas do INMET, uma linha por estação e hora, com os metadados da estação.
  orgao: Instituto Nacional de Meteorologia (INMET)
  pagina_oficial: https://portal.inmet.gov.br/dadoshistoricos
  licenca: "não informado pela fonte; a página de dados históricos não traz licença nem termo de uso (conferido em 2026-11-09)"
  periodicidade: um arquivo por ano, o do ano corrente republicado ao longo do ano (o de 2026 estava marcado "Até 31/10/2026")
  cobertura: {inicio: 2000, fim: em-curso}
  unidade: uma estação em uma hora (UTC)
  granularidade: {espacial: estação meteorológica, temporal: hora}
  formato_bruto: ZIP anual com um CSV por estação, Latin-1, separador ponto e vírgula, vírgula decimal, oito linhas de metadados antes do cabeçalho
  lake: {estado: convertido, particoes: [ano], chave: [codigo_wmo, data_hora_observacao], colunas: 26}
  unidades_de_medida:
    precipitacao_total: mm
    pressao_atmosferica: mB
    pressao_atmosferica_maxima: mB
    pressao_atmosferica_minima: mB
    radiacao_global: kJ/m²
    temperatura_ar: °C
    temperatura_orvalho: °C
    temperatura_maxima: °C
    temperatura_minima: °C
    temperatura_orvalho_maxima: °C
    temperatura_orvalho_minima: °C
    umidade_relativa_maxima: "%"
    umidade_relativa_minima: "%"
    umidade_relativa: "%"
    vento_direcao: graus
    vento_rajada_maxima: m/s
    vento_velocidade: m/s
    latitude: graus
    longitude: graus
    altitude: m
  dados_pessoais: nenhum
  eras:
    - {desde: "2019", mudanca: "Layout do CSV: data AAAA/MM/DD e hora HHMM UTC, valor ausente em branco; até 2018, data AAAA-MM-DD, hora HH:MM e valor ausente -9999"}
  revisado_em: 2026-11-09
  versao_fetcher: 0.6.2
---

# Dados históricos horários das estações automáticas (BDMEP)

## Resumo

Série horária das estações meteorológicas automáticas do INMET: precipitação, pressão atmosférica, radiação global, temperatura do ar e do ponto de orvalho (com máximas e mínimas da hora anterior), umidade relativa e vento. Cada linha traz também os metadados da estação (região, UF, nome, código WMO, coordenadas, altitude e data de fundação). Serve para estudos de clima e tempo por estação.

## Ficha técnica

<!-- gerado:ficha -->

| Campo | Valor |
|---|---|
| Dataset | `inmet/bdmep` |
| Órgão | Instituto Nacional de Meteorologia (INMET) |
| Página oficial | https://portal.inmet.gov.br/dadoshistoricos |
| Licença | não informado pela fonte; a página de dados históricos não traz licença nem termo de uso (conferido em 2026-11-09) |
| Periodicidade | um arquivo por ano, o do ano corrente republicado ao longo do ano (o de 2026 estava marcado "Até 31/10/2026") |
| Cobertura | 2000 a em-curso |
| Unidade (uma linha) | uma estação em uma hora (UTC) |
| Granularidade | espacial: estação meteorológica; temporal: hora |
| Formato bruto | ZIP anual com um CSV por estação, Latin-1, separador ponto e vírgula, vírgula decimal, oito linhas de metadados antes do cabeçalho |
| Estado no lake | convertido |
| Partições | `ano` |
| Chave | `codigo_wmo`, `data_hora_observacao` |
| Colunas | 26 |
| Unidades de medida | `precipitacao_total`: mm; `pressao_atmosferica`: mB; `pressao_atmosferica_maxima`: mB; `pressao_atmosferica_minima`: mB; `radiacao_global`: kJ/m²; `temperatura_ar`: °C; `temperatura_orvalho`: °C; `temperatura_maxima`: °C; `temperatura_minima`: °C; `temperatura_orvalho_maxima`: °C; `temperatura_orvalho_minima`: °C; `umidade_relativa_maxima`: %; `umidade_relativa_minima`: %; `umidade_relativa`: %; `vento_direcao`: graus; `vento_rajada_maxima`: m/s; `vento_velocidade`: m/s; `latitude`: graus; `longitude`: graus; `altitude`: m |
| Dados pessoais | nenhum |
| Eras | 2019: Layout do CSV: data AAAA/MM/DD e hora HHMM UTC, valor ausente em branco; até 2018, data AAAA-MM-DD, hora HH:MM e valor ausente -9999 |
| Revisado em | 2026-11-09 |
| Versão do fetcher | 0.6.2 |

## Origem e coleta

- O fetcher baixa do portal de dados históricos do INMET um ZIP por ano (`https://portal.inmet.gov.br/uploads/dadoshistoricos/<AAAA>.zip`). No bruto, cada arquivo é `inmet-bdmep_<AAAA>@<AAAAMMDD>.zip`, com a data da coleta; versões novas do mesmo ano ficam lado a lado.
- O ZIP do ano corrente é republicado e cada versão traz o ano inteiro até a data de corte. Na conversão só a versão mais recente do ano é lida, para não repetir horas.
- Cada ZIP traz um CSV por estação, com nome `INMET_<região>_<UF>_<código>_<estação>_<início>_A_<fim>.CSV`. Quando o ZIP traz dois recortes da mesma estação (houve o caso em 2026), o conversor mantém o que termina por último.
- Linhas em que todas as medidas estão ausentes são descartadas.

## Conteúdo

- Uma linha por estação e hora (UTC). Os cabeçalhos dos CSV dizem "Hora UTC".
- Cobertura anunciada: 2000 até o ano corrente (o portal lista os anos de 2000 a 2026; o de 2026 está marcado "Até 31/10/2026"). Conferido em 2026-11-09 pela listagem do bruto: um ZIP por ano de 2000 a 2026 (2026 com duas versões coletadas).
- Conferido numa amostra convertida (anos 2000, 2018, 2019 e 2026): 5 estações em 2000 (com dados a partir de 2000-05-07), 592 em 2018, 588 em 2019 e 565 em 2026 (até 2026-10-31 23:00 UTC). O número de estações varia de um ano para o outro.
- Era: até 2018 o CSV usa data `AAAA-MM-DD`, hora `HH:MM` e `-9999` para valor ausente; desde 2019, data `AAAA/MM/DD`, hora `HHMM UTC` e campo vazio. O conversor trata os dois e o resultado no lake é igual.

## Variáveis

As descrições vêm dos cabeçalhos dos próprios CSV do INMET (conferidos nos arquivos de 2000, 2018 e 2026). A página do INMET não traz dicionário de variáveis; o significado de "hora anterior" nas medidas máxima e mínima é o do cabeçalho ("NA HORA ANT. (AUT)"), sem detalhe adicional pela fonte.

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `codigo_wmo` | `CODIGO (WMO):` | texto | Código da estação meteorológica (WMO/INMET, por exemplo A001 ou B804), que identifica a estação junto com a hora da observação. | — | — |
| `nome_estacao` | `ESTACAO:` / `ESTAÇÃO:` | texto | Nome da estação meteorológica, como o INMET o escreve no cabeçalho do arquivo. | — | — |
| `sigla_uf` | `UF:` | texto | Sigla da unidade da federação da estação. | — | — |
| `sigla_regiao` | `REGIAO:` / `REGIÃO:` / `REGI?O:` | texto | Sigla da região do país da estação: N, NE, CO, SE ou S. O cabeçalho de 2019 vem com o acento corrompido ("REGI?O"). | — | — |
| `latitude` | `LATITUDE:` | número | Latitude da estação, em graus decimais (negativa ao sul do Equador). Pode variar levemente de um ano para o outro, pois o INMET recalcula as coordenadas. | graus | — |
| `longitude` | `LONGITUDE:` | número | Longitude da estação, em graus decimais (negativa a oeste de Greenwich). | graus | — |
| `altitude` | `ALTITUDE:` | número | Altitude da estação acima do nível do mar. Nula quando o arquivo não traz número: em alguns arquivos a fonte escreve F ou NULL nesse campo, sem explicar, e os dois viram nulo. | m | — |
| `data_fundacao` | `DATA DE FUNDACAO:` / `DATA DE FUNDAÇÃO:` / `DATA DE FUNDAÇÃO (YYYY-MM-DD):` | data | Data de fundação da estação. A fonte a escreve como AAAA-MM-DD até 2018 e como DD/MM/AA (ano de dois dígitos) depois; o contrato lê os dois (formatos ymd e dmy2, e dmy para o ano de quatro dígitos), e o ano de dois dígitos vale 2000 a 2068 de 00 a 68 e 1969 a 1999 de 69 a 99 (pivo_ano = 69). | — | — |
| `data_hora_observacao` | `Data Hora UTC` | data e hora | Instante da observação, em UTC. A fonte traz data e hora em duas colunas (AAAA-MM-DD e HH:MM até 2018; AAAA/MM/DD e HHMM UTC desde 2019); o conversor as junta em um instante ISO. | — | — |
| `precipitacao_total` | `PRECIPITAÇÃO TOTAL, HORÁRIO (mm)` | número | Precipitação total na hora. | mm | — |
| `pressao_atmosferica` | `PRESSAO ATMOSFERICA AO NIVEL DA ESTACAO, HORARIA (mB)` | número | Pressão atmosférica ao nível da estação na hora, em milibares (equivale a hectopascal). | mB | — |
| `pressao_atmosferica_maxima` | `PRESSÃO ATMOSFERICA MAX.NA HORA ANT. (AUT) (mB)` | número | Pressão atmosférica máxima na hora anterior (estação automática), em milibares. | mB | — |
| `pressao_atmosferica_minima` | `PRESSÃO ATMOSFERICA MIN. NA HORA ANT. (AUT) (mB)` | número | Pressão atmosférica mínima na hora anterior (estação automática), em milibares. | mB | — |
| `radiacao_global` | `RADIACAO GLOBAL (Kj/m²)` | número | Radiação global na hora, em quilojoules por metro quadrado (o cabeçalho escreve KJ/m² ou Kj/m²). | kJ/m² | — |
| `temperatura_ar` | `TEMPERATURA DO AR - BULBO SECO, HORARIA (°C)` | número | Temperatura do ar (bulbo seco) na hora. | °C | — |
| `temperatura_orvalho` | `TEMPERATURA DO PONTO DE ORVALHO (°C)` | número | Temperatura do ponto de orvalho na hora. | °C | — |
| `temperatura_maxima` | `TEMPERATURA MÁXIMA NA HORA ANT. (AUT) (°C)` | número | Temperatura máxima do ar na hora anterior (estação automática). | °C | — |
| `temperatura_minima` | `TEMPERATURA MÍNIMA NA HORA ANT. (AUT) (°C)` | número | Temperatura mínima do ar na hora anterior (estação automática). | °C | — |
| `temperatura_orvalho_maxima` | `TEMPERATURA ORVALHO MAX. NA HORA ANT. (AUT) (°C)` | número | Temperatura máxima do ponto de orvalho na hora anterior (estação automática). | °C | — |
| `temperatura_orvalho_minima` | `TEMPERATURA ORVALHO MIN. NA HORA ANT. (AUT) (°C)` | número | Temperatura mínima do ponto de orvalho na hora anterior (estação automática). | °C | — |
| `umidade_relativa_maxima` | `UMIDADE REL. MAX. NA HORA ANT. (AUT) (%)` | número | Umidade relativa do ar máxima na hora anterior (estação automática). | % | — |
| `umidade_relativa_minima` | `UMIDADE REL. MIN. NA HORA ANT. (AUT) (%)` | número | Umidade relativa do ar mínima na hora anterior (estação automática). | % | — |
| `umidade_relativa` | `UMIDADE RELATIVA DO AR, HORARIA (%)` | número | Umidade relativa do ar na hora. | % | — |
| `vento_direcao` | `VENTO, DIREÇÃO HORARIA (gr) (° (gr))` | número | Direção do vento na hora, em graus. | graus | — |
| `vento_rajada_maxima` | `VENTO, RAJADA MAXIMA (m/s)` | número | Rajada máxima do vento na hora. | m/s | — |
| `vento_velocidade` | `VENTO, VELOCIDADE HORARIA (m/s)` | número | Velocidade do vento na hora. | m/s | — |

## No lake

- Dataset `inmet/bdmep`, particionado por `ano` (o ano do ZIP de origem, que vem do caminho `ano=AAAA/` e não é coluna do arquivo); um Parquet por ano.
- O Parquet é tipado pelo contrato de colunas do fetcher (`contratos/bdmep.columns.toml`): as 17 medidas são `float64` com a unidade na coluna `Unidade / códigos` da tabela acima; latitude, longitude e altitude também; `data_fundacao` é `date`; `data_hora_observacao` é instante em UTC; os demais metadados são texto (o código da estação nunca vira número).
- Vírgula decimal vira ponto; `,2` e `-,5` (sem zero à esquerda) valem `0.2` e `-0.5`.
- Valor ausente (`-9999`, até 2018, ou campo vazio) vira nulo: `-9999` é a sentinela de nulo das medidas, sem outro significado. Qualquer outro valor que não seja número faz a conversão do ano falhar, em vez de virar nulo.
- Na `altitude`, os textos `F` e `NULL`, que a fonte escreve no lugar do número em alguns arquivos de estação, também viram nulo (conferido em todos os ZIPs coletados: nenhum outro metadado traz texto não numérico).
- Os nomes das medidas são reconhecidos pelo cabeçalho (prefixo sem acento), não pela posição; cabeçalho desconhecido ou repetido falha a conversão, e um rótulo de metadado fora do esperado também.
- `Data` e `Hora UTC` viram `data_hora_observacao`, com fuso UTC. Não pode haver duas linhas com a mesma estação e hora no ano; se houver, a conversão falha.
- A data de fundação com ano de dois dígitos (`07/05/00`) é lida pelo contrato (formato `dmy2`, `pivo_ano = 69`: 00 a 68 valem 2000 a 2068; 69 a 99, 1969 a 1999). Nos 12.593 arquivos de estação do bruto (2000 a 2026) a data vem como `AAAA-MM-DD` (5.994, até 2018) ou `DD/MM/AA` (6.599, desde 2019), e todas convertem.
- Os metadados da estação (oito linhas do topo do CSV) viram colunas repetidas em todas as linhas da estação.
- Linhas com todas as medidas ausentes são descartadas, por isso uma estação pode ter horas faltando.

## Cuidados de uso

- **Fuso.** `data_hora_observacao` está em UTC; para a hora local do Brasil, converta (a maior parte do país está em UTC−3).
- **Valores ausentes.** Há muitos nulos, em proporção que varia por coluna e ano. Na amostra de 2018, por exemplo, `radiacao_global` é nula em 2.045.405 de 4.632.236 linhas e `precipitacao_total` em 241.285; em 2000 `radiacao_global` é nula em 9.257 de 19.827 linhas. Calcule médias sobre os valores presentes e não trate nulo como zero.
- **Valores atípicos.** A conversão não aplica nenhum filtro de qualidade. Na amostra (2000, 2018, 2019, 2026) há `temperatura_orvalho` de −36,0 °C e `temperatura_ar` mínima de −8,0 °C, `radiacao_global` de até 47.976,8 e `precipitacao_total` de até 96,6 mm numa hora; confira esses extremos antes de usar. O INMET não informa se os dados passaram por controle de qualidade.
- **Altitude nula.** Na amostra de 2018, 52.308 linhas têm `altitude` nula e na de 2026, 6.122; em 2000 e 2019 nenhuma. Há também registros com `altitude` igual a 0,0. Não use a altitude como se estivesse sempre preenchida.
- **Máximas e mínimas "da hora anterior".** As colunas `*_maxima` e `*_minima` seguem o cabeçalho do INMET e se referem à hora anterior; a fonte não detalha mais que isso.
- **Ano corrente parcial.** O ZIP do ano corrente cobre só até a data de corte; não compare totais anuais do ano em curso com os de anos fechados.
- **Cobertura desigual.** O número de estações varia muito por ano (5 em 2000 e de 565 a 592 nos demais anos da amostra); séries de médias do país mudam de composição.
- Conferências feitas em 2026-11-09, com o fetcher 0.6.2, sobre uma amostra de quatro anos convertida localmente.
- Tipos conferidos em 2026-12-17, lendo todos os 27 ZIPs vigentes (2000 a 2026) com o contrato: 75.830.724 linhas, as mesmas do lake anterior, e nenhum valor fora do formato; nos anos de 2000, 2018, 2019 e 2026 convertidos, cada valor numérico e cada instante é igual ao do lake anterior.

## Exemplos

Temperatura média, mínima e máxima do ar por UF em 2023, sobre os valores presentes:

```python
import polars as pl

obs = pl.scan_parquet("lake/inmet/bdmep/**/*.parquet", hive_partitioning=True)
por_uf = (
    obs.filter(pl.col("ano") == 2023)
    .group_by("sigla_uf")
    .agg(
        pl.col("temperatura_ar").mean().alias("media"),
        pl.col("temperatura_ar").min().alias("minima"),
        pl.col("temperatura_ar").max().alias("maxima"),
        pl.col("temperatura_ar").count().alias("medicoes"),
    )
    .sort("sigla_uf")
    .collect()
)
```

## Referências

- Dados históricos do INMET: https://portal.inmet.gov.br/dadoshistoricos
