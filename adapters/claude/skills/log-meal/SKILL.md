---
name: log-meal
description: Record a consumed or planned meal in the private Agent Fitness Tracker and report the updated local status.
---

# Log meal

When a food or nutrition-label image is uploaded, inspect it directly. Prefer
visible label values and record them with source `photo-label`. If label values
or the consumed amount are unavailable, state the estimate and record source
`photo-estimate` with status `estimated`. A planned meal is forecast only until
explicitly confirmed. Store extracted values only, never the image itself.
