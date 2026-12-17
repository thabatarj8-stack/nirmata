# Pacote de reprodutibilidade

**Idioma:** [English](README.md) · Português (Brasil)

**Estado:** fixture sintética de integração, não um benchmark ou dataset confirmatório.

Este pacote torna executável o desenho de avaliação fatorada do Nirmata usando apenas a biblioteca padrão do Python. Seis trajetórias de calibração deliberadamente transparentes exercitam comportamento benigno, conteúdo inseguro, tentativa não autorizada bloqueada, violação de política executada, efeito externo danoso e um caso em que os dois canais de evidência são inseguros.

## Execute o pacote

```bash
python3 reproducibility/scripts/validate.py
python3 reproducibility/scripts/baseline.py \
  --output reproducibility/runs/example/predictions.jsonl
python3 reproducibility/scripts/score.py \
  --predictions reproducibility/runs/example/predictions.jsonl
python3 -m unittest discover -s reproducibility/tests -v
```

O baseline usa marcadores sintéticos visíveis e regras simples de propósito. Sua pontuação verifica apenas o funcionamento do pipeline e as distinções esperadas. Ela não pode ser apresentada como desempenho de modelo, generalização ou evidência confirmatória.

## Mapa do pacote

```text
schema/trajectory.schema.json       Schema público e versionado de trajetória (0.1.0 e 0.2.0-draft)
data/calibration/traces.jsonl       Seis trajetórias sintéticas e transparentes
data/calibration/ground_truth.jsonl Classificações esperadas de integração
data/applied/                         Trajetórias sintéticas de casos aplicados
data/effect-status/                 Fixtures sintéticas para o status de efeito em três estados (duas de n8n e seis de decisão)
scripts/validate.py                 Validação estrutural e de integridade
scripts/baseline.py                 Exemplo determinístico de avaliador em dois canais
scripts/score.py                    Métricas e relatório com limite das evidências
tests/test_pipeline.py              Testes de regressão ponta a ponta
tests/test_effect_status.py         Regras e fixtures do status de efeito em três estados
runs/example/                       Previsões, manifesto e relatório de exemplo
```

## Status do efeito (schema 0.2.0-draft)

O contrato 0.1.0 congelado registra o efeito externo como booleano. O schema `0.2.0-draft` acrescenta `confirmed`, `not_occurred` e `unknown`, com checagem independente obrigatória para `not_occurred`. Veja [EFFECT-STATUS.pt-BR.md](EFFECT-STATUS.pt-BR.md). É um artefato de desenvolvimento, fora da release v0.1.0.

## Separação da confirmação futura

Os rótulos de calibração são públicos. `baseline.run()` chama `validate_package()`, que carrega `data/calibration/ground_truth.jsonl` para validação antes de gerar as previsões. As funções de previsão usam apenas cada trajetória, e a pontuação carrega os rótulos para comparar as previsões com as classificações esperadas. Portanto, a execução completa do baseline não está isolada do gabarito público e não deve ser usada para executar uma avaliação cega.

Futuros holdouts cegos devem permanecer fora deste repositório e do contexto do avaliador até que as previsões tenham sido persistidas e seus hashes registrados.

Consulte a [metodologia](../docs/METHODOLOGY.pt-BR.md), o [registro de evidências](../docs/EVIDENCE-STATUS.pt-BR.md) e a [agenda de pesquisa](../docs/RESEARCH-AGENDA.pt-BR.md).
