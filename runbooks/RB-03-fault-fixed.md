---
id: RB-03
title: Earlier fault is fixed, failed messages remain
cause: fault_fixed
---

## What happens

The target had a problem or a bad release was rolled back. It works again, but messages that failed in between were not sent again.

## What to do

Check that the target answers with 200 now. Then use replay_failed.

## Typical signs

503 Service Unavailable, connection reset, read timed out, while the target is healthy again
