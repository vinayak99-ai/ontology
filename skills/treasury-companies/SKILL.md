---
name: treasury-companies
description: Monitors listed companies whose main business is holding crypto (digital asset treasury companies): coins held, mNAV premium or discount, debt against holdings, buying or selling, and what that means for the coins they hold. Use for treasury companies, DATs, mNAV, or corporate holders of a coin.
---
# Treasury companies

## Steps
1. `treasury_monitor` over the period (default last 90 days): holdings, value, market cap, mNAV now and at the start, debt and preferred against holdings, change in holdings, flags.
2. `resolve_asset` for each coin the companies hold, then `returns_risk` for those coins over the same period.
3. `get_prices` for those coins over the period, then compare the companies' total holdings with circulating supply to show how much of the coin they own (state the share in words from the two results; do not calculate it yourself if a tool can).
4. `holder_concentration` for those coins, since large company holdings show up as large wallets.
5. `regulatory_tracker` and `news_search` with include_market_news over the period, for index decisions, rules and company news.

## Output
- Table: company, coin, holdings value, mNAV now and at the start, debt to holdings, change in holdings, flags.
- One line per company on its position: premium, near par or discount.
- For each coin: how much the companies hold, and the risk if they sell.

## How to read it
- mNAV above 1: the company can issue shares to buy more coins without diluting holders.
- mNAV below 1: raising money to buy coins dilutes holders; selling coins or buying back shares becomes more likely.
- High debt against holdings: a fall in the coin can force sales.
- Companies selling coins: watch for pressure on the coin's price.

## Checks
- mNAV uses enterprise value (market cap plus debt and preferred, minus cash).
- Company figures come from filings and can lag.
- No recommendation on the shares or the coins.
