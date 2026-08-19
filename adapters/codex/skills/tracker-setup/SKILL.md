---
name: tracker-setup
description: Set up a new private Agent Fitness Tracker data directory when a user wants to start calorie or weight tracking.
---

# Tracker setup

Explain that the data is sensitive and local. Ask the user for adult status,
whether medical guidance is needed, timezone, locale, goal, daily calorie target,
protein target and weekend buffer. Do not prescribe aggressive targets.

Preview an absolute `tracker init` command using a new data directory outside
the repository and outside Git. Run it only after the user confirms the exact
path and values. Never initialize a non-empty directory or overwrite data.
