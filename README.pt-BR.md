# authorizer

[English](README.md) | **Português**

Lê pagamentos de uma fila, aprova ou recusa cada um e informa a decisão à [payments-api](https://github.com/IsabelaaTeixeira/atalaia-payments-api). Serviço de exemplo da plataforma [Atalaia](https://github.com/IsabelaaTeixeira/atalaia). Nenhum pagamento real é processado.

## Regras

| Situação | Decisão |
|---|---|
| Quem paga e quem recebe são iguais | Recusado, `self_payment` |
| Valor acima de `LIMIT_CENTS` | Recusado, `limit_exceeded` |
| Qualquer outro caso | Aprovado |

## Quando algo falha

| Situação | O que acontece com a mensagem |
|---|---|
| Decisão gravada | Sai da fila |
| payments-api indisponível | Fica e é entregue de novo |
| Pagamento já tem outra decisão | Sai da fila, com um erro no log |
| Mensagem malformada | Fica, e o SQS a move para a fila de mensagens mortas depois de várias tentativas |

O serviço nunca grava no banco de pagamentos. Só a payments-api faz isso.

## Configuração

| Variável | Padrão | Significado |
|---|---|---|
| `QUEUE_URL` | obrigatória | Endereço da fila SQS |
| `PAYMENTS_URL` | obrigatória | Endereço interno da payments-api |
| `LIMIT_CENTS` | `500000` | Maior valor aprovado, em centavos |
| `HEALTH_PORT` | `8081` | Porta de `GET /livez` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | desligado | Destino de rastros e métricas |

## Desenvolvimento

Requisitos: `uv`, Docker e `make`.

```bash
make lint    # estilo e tipos
make test    # sobe um SQS local e roda todos os testes
make clean   # desliga
```

Para rodar com o resto do sistema, use `make services-up` no repositório da plataforma.
