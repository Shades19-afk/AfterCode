# Troubleshooting

| Symptom | Recovery |
|---|---|
| CLI missing | Activate the Python 3.12 environment. Run `python -m aftercode.product doctor` from the extracted root. For npm use the local binary or set AFTERCODE_PYTHON. |
| Dashboard returns 404 | Build the export from source with Node 24, or extract the entire preview ZIP. Restart the API. |
| Port unavailable | Use `python -m aftercode.product serve --port 8877`. Update the browser and editor. Browser preferences and guides are per origin. |
| Browser launch error | Check Environment, browser binaries and host libraries. Browser discovery alone does not prove launch. Use static inspection while resolving dependencies. |
| Skipped or inconclusive | Inspect the area note. Supply missing inputs, review permissions or fix the target. BOLT discards unreliable samples after HTTP or script errors. |
| Stale source or missing traces | Refresh the index and review a new plan. Retention can remove media independently of reports. |
| Cannot discover a model | Confirm the local service and installed models. Install requirements-ai.txt. Keep external access off unless explicitly wanted. |
| Slow or sensitive logs | Sanitize locally first. Pipelines accepts UTF-8 logs or supported archives up to 2 MiB. Large pastes are staged in memory for review. Audit Centre accepts UTF-8 text up to 512 KiB. |
| Interrupted run | Stop from the owning workspace. After restart review retained evidence and renew approvals. Do not infer failure or success from an incomplete check. |
