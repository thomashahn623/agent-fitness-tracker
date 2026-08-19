---
name: log-meal
description: Record a consumed or planned meal in the private Agent Fitness Tracker and report the updated local status.
---

# Log meal

Prefer user-provided label values. Otherwise mark the entry `estimated` and say
so. Use `actual` for consumed food and `planned` only for a forecast. Invoke
`tracker meal add`, then `tracker status`. Never silently turn planned food into
actual intake; use `tracker meal confirm <record-id>` only when the user says it
was eaten.
