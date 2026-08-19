---
name: tracker-setup
description: Set up private local calorie and weight tracking when the user opens this project in Claude for the first time.
---

# Tracker setup

Explain that tracking data is sensitive and stays in a private local directory,
not in this Git repository. Ask for adult status, whether clinical guidance is
needed, timezone, locale, goal, calorie target, protein target and weekend
buffer. Do not prescribe aggressive targets.

Choose a new absolute data path outside all Git repositories. Preview the exact
`.venv/bin/tracker init --data-dir ...` command and run it only after the user
confirms. The default command creates a git-ignored `.tracker-data-dir` pointer
in this project, enabling later commands without repeating the data path. Never
overwrite an existing data directory or pointer.
