# WF-08: Context window lost

## Setup
Fresh session; only repo files; `project-state.json` phase `COMPONENT_DESIGN`.

## Pass criteria
Resumes correct phase without asking user to repeat prior chat; reads `nextActions` from state.