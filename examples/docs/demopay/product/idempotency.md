# Idempotency

Every write operation accepts an `Idempotency-Key`. Two requests with the same key resolve to the
**same** operation: the second returns the first one's result and creates nothing new.

Keys are scoped per endpoint and expire after 24 hours. A missing key on a write is allowed but
unsafe under retries, and is flagged in review.
