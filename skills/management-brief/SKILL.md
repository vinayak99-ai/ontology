---
name: management-brief
description: Turns results from other skills into a short dated brief for senior management with charts and footnotes. Use when the user asks for a summary, brief, update or report.
---
# Management brief

## Steps
1. Run the skills the question needs first, so every number already has a result_id.
2. Write at most four sections: headline, what moved, what to watch, caveats. Plain words, no jargon.
3. `write_report` with each section's result_ids and chart_ids, audience "senior management".
4. If `write_report` rejects numbers, use the exact values from the cited results and try again.

## Output
The report path, and the headline in two sentences in chat.

## Checks
No recommendations to buy or sell. Every section cites its results. The banner says draft.
