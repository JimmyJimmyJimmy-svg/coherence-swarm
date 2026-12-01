# Stripe setup

1. dashboard.stripe.com > switch on **Test mode** (top right). Start in test mode; live mode moves real money.
2. Developers > API keys > **Create restricted key**. Give it only what you use:

| Use | Permission |
|---|---|
| `smoke` (default) | Customers: Read |
| `smoke --write` | Customers: Write |
| `poll-sessions` | Checkout Sessions: Read |
| invoices / subscriptions you read yourself | Invoices: Read, Subscriptions: Read, Products: Read, Charges: Read |

   Leave everything else as None. A restricted key that leaks can do only what you ticked.
3. Put it in `<organism>/.env` as `STRIPE_SECRET_KEY=rk_test_...` (the file is chmod 600 and git-ignored).
4. Webhooks (optional): Developers > Webhooks > add endpoint > copy the signing secret into `STRIPE_WEBHOOK_SECRET`.
   Subscribe only to the events you handle (for example `checkout.session.completed`, `invoice.paid`).
5. Run `organism smoke stripe`. Expect `SMOKE stripe PASS test key; customers readable`.

Going live: create a separate restricted live key with the same minimal permissions and pass `--allow-live` where
you mean it. Cost: Stripe charges per successful payment; API calls and test mode are free.
