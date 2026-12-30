---
id: RB-08
title: One message blocks the queue
cause: blocking_message
---

## What happens

The consumer tries the same message again and again, and all other messages wait behind it.

## What to do

Use park_message to move it to the failed messages. Then the queue moves again, and the sender can correct the message.

## Typical signs

redelivery count high, same message id again, rollback, poison message, backout threshold not set
