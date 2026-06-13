# QuickBooks Online Unofficial API

Unofficial Python integrations for QuickBooks Online.

## Integrations

- `quickbooks_online_quickbooks_get_company_info.py` - `quickbooks_get_company_info` (69 live events).
- `quickbooks_online_quickbooks_list_bank_accounts.py` - `quickbooks_list_bank_accounts` (7 live events).
- `quickbooks_online_quickbooks_get_bank_transactions.py` - `quickbooks_get_bank_transactions` (5 live events).

## Usage

Each file exposes a `run(input, context)` or `run(headers, input)` style entrypoint, matching the source integration runtime.
Authenticated request headers/cookies are expected to be supplied by the caller when required.

Install dependencies:

```bash
pip install -r requirements.txt
```

## Info

This unofficial API is built by [Integuru.ai](https://integuru.ai/).

For custom requests or hosted authentication, contact richard@taiki.online.

See the [complete list of APIs by Integuru](https://github.com/Integuru-AI/APIs-by-Integuru).
