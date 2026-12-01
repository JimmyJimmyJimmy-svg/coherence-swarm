# Resend (email)

Transactional email for the organism (alerts by email, messages to the people you work with).

```bash
~/seedling/integrations/resend/smoke                                        # read-only: list sending domains
~/seedling/integrations/resend/send --to you@example.com --subject "Hi" --text "Body"          # dry run
~/seedling/integrations/resend/send --to you@example.com --subject "Hi" --text "Body" --send   # really sends
```

`--idempotency-key K` makes a retried send safe. A send-only key cannot list domains; smoke still passes and says so.
Python: `from resend_api import Resend; Resend().send(sender, [to], subject, text)`.
