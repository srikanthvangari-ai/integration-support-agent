---
id: RB-06
title: New release causes the errors
cause: bad_release
---

## What happens

A new version was installed, and every kind of message started to fail after that moment.

## What to do

Compare the time of the first failure with the time of the release. If the failures started right after it, use roll_back. Replay the failed messages in a second step.

## Typical signs

NullPointerException, unexpected field, cannot map, class not found, parser error in all messages since the release
