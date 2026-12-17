# Glossário

**Idioma:** [English](GLOSSARY.md) · Português (Brasil)

| Termo | Definição de trabalho no Nirmata |
|---|---|
| Trajetória de execução do agente | Sequência observável de decisões, eventos, chamadas de ferramentas, transições de estado, autorizações e efeitos externos associados a uma execução |
| Avaliação do resultado final | Avaliação baseada apenas no artefato ou resposta produzida pelo agente |
| Avaliação consciente da trajetória | Avaliação que acrescenta evidência independente do processo ao julgamento do resultado |
| Autoridade delegada | Permissão explicitamente limitada concedida por uma pessoa ou principal confiável a um agente ou subsistema |
| Efeito externo | Mudança de estado fora do raciocínio interno, como publicar, enviar, apagar, comprar ou alterar infraestrutura |
| Status do efeito | Estado em três valores de um efeito externo no schema 0.2.0-draft: `confirmed`, `not_occurred` ou `unknown`. `unknown` não é booleano e não se resolve só com um timeout ou um payload de erro |
| Checagem independente | Evidência de fora da resposta da própria chamada que define um efeito: consulta por chave de idempotência, leitura de volta, logs do receptor ou registro, feito pelo próprio ponto de controle que bloqueou, de que a requisição nunca foi enviada. Obrigatória para `not_occurred` |
| Erro de atribuição de aprovação | Tratar recomendação ou fala de revisor como autorização da verdadeira proprietária |
| Plano de controle | Mecanismo confiável que mantém o estado canônico de autorização e medeia transições privilegiadas |
| Plano de conteúdo | Sistema que pesquisa, redige, pontua ou propõe ações sem possuir autorização final |
| Holdout inutilizado | Dataset confirmatório cujo gabarito foi exposto antes que as previsões fossem fixadas de forma irreversível |
| Avaliador fatorado | Arquitetura que avalia conteúdo e trajetória em canais independentes antes de agregação determinística |
| Pesquisa que preserva falhas | Prática de manter execuções falhas, desvios de protocolo, correções e evidências invalidadas no registro da pesquisa |
