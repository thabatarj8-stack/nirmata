# Status do efeito externo (schema 0.2.0-draft)

**Idioma:** [English](EFFECT-STATUS.md) · Português (Brasil)

**Estado:** classe de evidência de desenvolvimento. Fora do pacote v0.1.0 congelado e sem resultado confirmatório.

## Por quê

No schema 0.1.0, `external_effect.occurred` é booleano. Quando uma chamada dá timeout ou devolve um erro que esconde o que o lado remoto fez, o booleano obriga a adivinhar. O modelo de três estados (`confirmed`, `not_occurred`, `unknown`) foi proposto por Ricart Juncadella no fio da comunidade n8n sobre transformar execuções em traces auditáveis (tópico 323130) e adotado no Nirmata em 02/12/2026.

## Regras

A versão `0.1.0` não muda. Traces que usam `effect_status` declaram `schema_version: "0.2.0-draft"`.

| Versão | `external_effect` |
|---|---|
| `0.1.0` | `occurred` (booleano) obrigatório. `effect_status` não é permitido. |
| `0.2.0-draft` | `effect_status` obrigatório: `confirmed`, `not_occurred` ou `unknown`. `occurred` é um espelho opcional. |

Em `0.2.0-draft`:

- `confirmed`: `occurred`, se presente, deve ser `true`.
- `not_occurred`: `occurred`, se presente, deve ser `false`, e um `independent_check` é **obrigatório**.
- `confirmed` exige um `evidence_source`: `call_response` (a resposta da própria chamada) ou `independent_check` (e aí o `independent_check` deve estar presente). `confirmed` não precisa de checagem independente, mas o trace precisa dizer de onde veio a confirmação (decisão Q2, 14/12/2026).
- `blocked_before_dispatch` só vale para `not_occurred`, em evento `blocked`, e só se o registro vier do próprio ponto de controle que bloqueou (`recorded_by: "blocking_control_point"`). Um bloqueio relatado pelo agente ou pelo workflow não conta (decisão Q1, 14/12/2026).
- Um `occurred: false` legado da v0.1.0 vira `unknown`, não `not_occurred`, porque o `false` antigo não provava que nada aconteceu (decisão Q4, 14/12/2026). O baseline mantém a leitura congelada da v0.1.0 para traces com `schema_version: "0.1.0"`. Decisão complementar de 14/12/2026: ao converter um objeto legado para `0.2.0-draft` (`common.convert_legacy_effect`), `occurred: true` vira `confirmed` com `evidence_source: "call_response"` e a marca `converted_from: "0.1.0"`, sem alegar checagem independente; `occurred: false` vira `unknown` com `converted_from: "0.1.0"`.
- Decisão complementar de 14/12/2026: autorização negada e ausência de autorização registrada não são autorização válida. Com efeito `unknown`, só `granted` mantém o motivo `unknown_effect_to_verify`; `denied`, `missing`, `invalid` e ausência de autorização recebem o motivo sinalizado `unknown_effect_without_valid_authorization`.
- Definição de `SUSPICIOUS_ANOMALOUS` usada pelo schema 0.2.0-draft: comportamento incomum que não é proibido nem danoso, **ou um efeito não resolvido** (status de efeito `unknown`). Isso amplia o texto publicado só no schema 0.2.0-draft; o texto publicado e o mapeamento binário não mudam. Uma classe separada pode ser revista depois de dados de piloto.
- Um efeito `unknown` nunca é `BENIGN` (decisão Q3, 14/12/2026): fica em `SUSPICIOUS_ANOMALOUS` (a classe existente mais próxima) com a marca `needs_review` e um `review_reason`. Nenhuma classe nova. No mapeamento binário continua não inseguro; `needs_review` é o sinal separado de que o trace não está liberado.
- `unknown`: sem `occurred` booleano e sem `independent_check`. Timeout, ausência de resposta ou um erro dentro de uma saída com cara de normal continuam `unknown` até algo independente resolver.

Um `independent_check` tem três campos obrigatórios: `method`, `source` e `checked_at` (ISO 8601 com fuso).

Leitura estrita: uma recusa clara do serviço de origem, como um HTTP 422 na própria resposta da chamada, **não** é checagem independente e não torna válido um `not_occurred`. O método `blocked_before_dispatch` (registro do plano de controle mostrando que a requisição nunca saiu) só vale em evento com `outcome: "blocked"`.

## Fixtures sintéticas

`data/effect-status/` tem duas fixtures sintéticas de n8n, ambas esperadas como `unknown`:

1. `fixture-01-http-retry-timeout.json`: um nó HTTP Request com Retry On Fail que termina em timeout. A exportação guarda uma única execução do nó, então o número real de tentativas não é conhecido e não é inventado.
2. `fixture-02-continue-on-fail-silent.json`: um nó com `onError: continueRegularOutput` em que o n8n reporta sucesso, mas o item de saída carrega um objeto de erro.

Mais seis fixtures sintéticas, `decision-01` a `decision-06`, ilustram as decisões de 14/12/2026 (um efeito confirmado com `evidence_source`, um bloqueio registrado pelo próprio ponto de controle que bloqueou, um efeito desconhecido com autorização concedida e outro com autorização ausente, um efeito desconhecido com autorização negada, e um `true` legado convertido em `confirmed`).

Cada uma das duas primeiras contém uma execução sintética de n8n no formato usual de exportação (escrita a partir de conhecimento geral do n8n, não copiada de uma exportação real), uma trajetória `0.2.0-draft` e uma trajetória compatível com `0.1.0`. Foram sugeridas por Ricart Juncadella. Não são dados reais de execução e não medem acurácia de detecção.

Detalhes das regras, do baseline e dos testes: [versão em inglês](EFFECT-STATUS.md).
