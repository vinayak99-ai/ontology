---
name: token-unlocks
description: Lists coming token unlocks with their size against supply and trading volume, and shows how prices moved around past unlocks. Use for "what unlocks are coming", "supply overhang", or whether an unlock is a risk for a token.
---
# Token unlocks and supply

## Steps
1. If tokens are named, `resolve_asset` for each and stop for any that are not covered.
2. `token_unlocks` with days_ahead (default 60) and min_share 0.01 to keep unlocks of at least 1% of supply. This gives date, recipient, tokens, value at today's price, share of supply and days of trading volume.
3. `past_unlock_moves` for the same tokens, or for all tokens with min_share 0.03, to show price changes around earlier unlocks.
4. `get_prices` for the tokens with the largest coming unlocks over the last 90 days, then `make_chart` of price_usd.
5. `news_search` for those tokens over the last 30 days.

## Output
- Table of coming unlocks, largest share of supply first: date, recipient, share of supply, value, days of volume.
- For each large unlock, one line on how big it is relative to trading.
- What happened around past unlocks, with the number of cases.

## How to read it
- Share of supply shows dilution. Days of volume shows how hard the market would find it to absorb if all of it were sold.
- Team and investor unlocks are sold more often than ecosystem ones.
- Markets often price an unlock in before the date, so the move can come early.

## Checks
- Unlocked tokens are not always sold; say "could add supply", not "will be sold".
- Past patterns from a few cases are weak. Give the count.
- No buy or sell recommendation.
