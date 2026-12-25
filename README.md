# authorizer

**English** | [Português](README.pt-BR.md)

Reads payments from a queue, approves or declines each one and reports the decision to [payments-api](https://github.com/IsabelaaTeixeira/atalaia-payments-api). Example service of the [Atalaia](https://github.com/IsabelaaTeixeira/atalaia) platform. No real payment is processed.

## Rules

| Situation | Decision |
|---|---|
| Payer and merchant are the same | Declined, `self_payment` |
| Amount above `LIMIT_CENTS` | Declined, `limit_exceeded` |
| Anything else | Approved |

## When something fails

| Situation | What happens to the message |
|---|---|
| Decision saved | Removed from the queue |
| payments-api unavailable | Stays and is delivered again |
| Payment already has another decision | Removed, with an error in the log |
| Malformed message | Stays, and SQS moves it to the dead-letter queue after too many attempts |

The service never writes to the payments database. Only payments-api does.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `QUEUE_URL` | required | SQS queue address |
| `PAYMENTS_URL` | required | Internal address of payments-api |
| `LIMIT_CENTS` | `500000` | Largest amount approved, in cents |
| `HEALTH_PORT` | `8081` | Port of `GET /livez` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | off | Where traces and metrics go |

## Development

Requirements: `uv`, Docker and `make`.

```bash
make lint    # style and types
make test    # starts a local SQS, then runs every test
make clean   # stops it
```

To run it with the rest of the system, use `make services-up` in the platform repository.
