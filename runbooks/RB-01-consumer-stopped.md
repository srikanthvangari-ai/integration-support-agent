---
id: RB-01
title: Consumer has stopped
cause: consumer_stopped
---

## What happens

The program that reads the queue is not running. Messages wait, but nothing is lost.

## What to do

Check that the target is healthy. Then use restart_consumer.

## Typical signs

consumer status stopped, exited, killed, out of memory, no active consumer, queue grows and nothing is processed
