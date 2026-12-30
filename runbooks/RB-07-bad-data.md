---
id: RB-07
title: One message has wrong content
cause: bad_data
---

## What happens

The target works, and other messages pass. A few messages have a value that the target refuses.

## What to do

A replay cannot help. Use hand_over to the team of the sender, so that they correct the value and send it again.

## Typical signs

400 Bad Request, 422, value not allowed, mandatory field is empty, unknown article, invalid date, wrong unit
