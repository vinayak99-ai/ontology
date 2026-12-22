---
name: regulatory-watch
description: Summarises new rules, proposals and enforcement by jurisdiction and topic, and maps each to the covered assets it touches. Use for regulation, policy or compliance questions about digital assets.
---
# Regulatory watch

## Steps
1. `regulatory_tracker` for the period (default last 120 days), filtered by asset class or jurisdiction if asked.
2. For each event, `list_assets` with that asset class to show which covered assets it touches.
3. For stablecoin rules, `stablecoin_flows` over the period after the event; for fund rules, `get_fund_data`.
4. `news_search` with include_market_news over the same period for related headlines.

## Output
- Table: date, jurisdiction, topic, status (proposed, final, enforcement), asset class, covered assets touched.
- One plain-language line per event on what changes and for whom.
- What to watch next: comment deadlines, effective dates, open consultations.

## Checks
- This is a summary, not legal advice. Say so, and suggest legal or compliance review for anything that affects the firm.
- Keep proposed rules clearly separate from final ones.
