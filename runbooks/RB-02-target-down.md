---
id: RB-02
title: Target system is down
cause: target_down
---

## What happens

The target does not answer or answers with a server error. The messages are fine.

## What to do

Do not replay and do not add consumers, because every attempt fails. Use hand_over to the team of the target.

## Typical signs

503 Service Unavailable, 502 bad gateway, connection refused, timed out, host not reachable
