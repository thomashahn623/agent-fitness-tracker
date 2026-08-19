---
name: log-meal
description: Read a food or nutrition-label photo uploaded in Claude, record the meal in the local tracker, and report actual intake versus forecast.
---

# Log meal from a photo or text

When the user uploads a food, package or nutrition-label photo and indicates it
was eaten or asks to track it, inspect the image directly.

1. Prefer visible label values: identify the product, serving size and kcal plus
   protein for the consumed portion. Use `--source photo-label`.
2. If no usable label or quantity is visible, make a conservative estimate,
   explicitly state the assumption, and use `--status estimated --source photo-estimate`.
3. A photo explicitly described as later/for planning is `--status planned`; it
   must not count toward actual intake until the user confirms it. Otherwise a
   tracking request is recorded as `actual`.
4. Run `.venv/bin/tracker meal add --name ... --kcal ... --protein-g ... --status ... --source ...`, then `.venv/bin/tracker status`.

Do not store the image or claim values are verified if they were estimated.
Clearly distinguish actual intake from a planned forecast in the reply.
