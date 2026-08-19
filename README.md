# Agent Fitness Tracker

Private, local-first calorie and weight tracking for Codex and Claude. No cloud,
telemetry, food database, or network calls are required.

## Install

Requires Python 3.11–3.13.

```bash
git clone https://github.com/<your-account>/agent-fitness-tracker.git
cd agent-fitness-tracker
python3 -m venv .venv
.venv/bin/pip install -e .
```

Install the adapter folders into your agent's skills directory according to its
own skill-installation guidance. `adapters/codex/skills/` and
`adapters/claude/skills/` are deliberately separate; they share only the
installed `tracker` command.

## First run

Your data is sensitive health-related personal data. Choose a new, private
folder outside the checkout and outside any Git repository. The command refuses
non-empty directories, repositories, and paths inside this project.

```bash
.venv/bin/tracker init --data-dir "$HOME/.local/share/agent-fitness-tracker" \
  --goal lose --daily-calorie-target 2200 --protein-target-g 150
```

The setup skill gathers these values conversationally and previews the command
before it is run. The data directory contains a local `.gitignore`, but backup,
encryption and sync choices remain the user's responsibility.

## Commands

```bash
.venv/bin/tracker meal add --data-dir "$HOME/.local/share/agent-fitness-tracker" \
  --name "Skyr" --kcal 150 --protein-g 20 --status actual
.venv/bin/tracker weight add --data-dir "$HOME/.local/share/agent-fitness-tracker" \
  --kg 83.7 --condition "morning, fasted"
.venv/bin/tracker status --data-dir "$HOME/.local/share/agent-fitness-tracker"
.venv/bin/tracker calibrate --data-dir "$HOME/.local/share/agent-fitness-tracker" --dry-run
```

`planned` meals are forecast only. Run `tracker meal confirm <record-id>` after
eating one so it counts as actual intake. Calibration needs at least 21 days,
three weigh-ins and 21 logged meals. It is proposal-only unless the user runs
`--apply --yes`.

## Health boundary

This is a logging tool, not medical advice. It must not be used to prescribe
aggressive targets. Adults who are pregnant, underweight, have an eating-disorder
risk, or have a medical condition should obtain individual clinical guidance.

## Development

```bash
python3 -m unittest discover -s tests -v
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/tracker --help
```
