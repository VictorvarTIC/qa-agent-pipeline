# Refund window

A refund may only be requested within the **refund window**: `refund_window_days` after the
payment's `created_at`. A request after the window closes is rejected with `422` and the reason
`refund_window_closed`.

The window is measured from the payment date, not the previous refund. The boundary is inclusive:
a request exactly `refund_window_days` after the payment is still allowed; one day later is not.
