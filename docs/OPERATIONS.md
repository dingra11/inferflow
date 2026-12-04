# Operations guide

## Acceptance walkthrough

1. Confirm the worker cards show two reachable workers.
2. Submit a prompt in streaming mode; inspect first-text and elapsed timings.
3. Repeat in JSON mode and compare the response shape.
4. Configure a compatible pretrained model separately for actual generation. Demo outputs are echoes, not AI responses.

## Troubleshooting

- Confirm port 8100 is free before starting. Use `lsof -i :8100` on macOS.
- Check server logs and the browser Network panel for unsuccessful API calls.
- Restart with a fresh test data directory when reproducing persistence tests. Never delete production data to troubleshoot.
- Run `./scripts/check.sh` after modifying source.
- Use the README to configure external dependencies and benchmark commands.

## Deployment boundary

Bind to loopback for local development. Before public deployment implement authentication, TLS, appropriate authorization, rate limits, observability, secret rotation and retention policies. External integrations require independent verification.
