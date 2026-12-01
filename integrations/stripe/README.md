# Stripe

Lets the organism read payments and react to them, with no SDK (python3 stdlib).

What the organism uses it for:
- check that a payment landed before granting something (credits, access) — `poll-sessions`, no public webhook needed
- verify webhook signatures if you do run a webhook endpoint — `verify_webhook()` / `verify-webhook`
- make handlers idempotent when Stripe delivers the same event twice — `EventLedger`

Commands (run from inside your organism; keys come from its `.env`). `~/seedling` is where you cloned the toolkit; `organism smoke <name>` runs the smoke from anywhere in the organism:

```bash
~/seedling/integrations/stripe/smoke                    # read-only: list 1 customer
~/seedling/integrations/stripe/smoke --write            # create one test customer, then delete it
~/seedling/integrations/stripe/stripe_client.py get /v1/customers limit=3
~/seedling/integrations/stripe/stripe_client.py poll-sessions --since-hours 24 --mark
~/seedling/integrations/stripe/stripe_client.py verify-webhook --header "$STRIPE_SIGNATURE" < body.json
```

Safety: live keys (`sk_live_`, `rk_live_`) are refused unless you pass `--allow-live`. Read the money from the
session (`amount_total`, `currency`) and check it against your own price table; never trust `metadata` alone.
Signature checks fail closed: an empty webhook secret is an error, never a skip.

Library use (python):

```python
from stripe_client import Stripe, verify_webhook, EventLedger
event = verify_webhook(raw_body, signature_header, os.environ["STRIPE_WEBHOOK_SECRET"])
if EventLedger(path).mark(event["id"]):   # False = duplicate delivery, do nothing
    handle(event)
```

Tests: `python3 integrations/stripe/tests/test_stripe.py` (fake API on 127.0.0.1). To test against Stripe's own
mock instead, run stripe-mock and set `STRIPE_API_BASE=http://127.0.0.1:12111`.
