---
id: RB-09
title: Consumer is too slow
cause: slow_consumer
---

## What happens

The consumer runs without errors, but more messages arrive than it can process.

## What to do

Check that the target is not slow. Then use add_consumer.

## Typical signs

queue grows, high backlog, arriving more than processed, no errors in the log
