# Example runs

`run_examples.py` walks through two demo prompts by following their skills step by step, then writes HTML reports. It is a scripted stand-in for the LLM workflow; it does not call an LLM.

| Prompt | Skills | Report |
|---|---|---|
| "Alder Coin fell sharply last week. Was that crypto or the wider market?" | macro-vs-crypto-move | `output/alder_coin_crypto_or_macro_move.html` |
| "If Sample Mint Ltd had a problem, what in our coverage is exposed?" | exposure-scenario, management-brief | `output/sample_mint_ltd_exposure_brief.html` |

```
python demo_data/generate.py demo_data/out
python examples/run_examples.py demo_data/out examples/output
```

All numbers are fictional.
