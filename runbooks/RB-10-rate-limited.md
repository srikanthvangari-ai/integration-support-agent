---
id: RB-10
title: Target limits the number of calls
cause: rate_limited
---

## What happens

The target accepts only a certain number of calls and refuses the rest for a while.

## What to do

Do not add consumers, because that makes it worse. Use hand_over to the team of the target to agree a higher limit.

## Typical signs

429 Too Many Requests, quota exceeded, throttled, rate limit reached, retry later
