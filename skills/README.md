# Skills

A skill is a written procedure the LLM follows for one kind of question. Skills call tools; tools never call skills.

| Skill | Use it for |
|---|---|
| macro-vs-crypto-move | "Why did X fall?" Was it the wider market or something specific to crypto? |
| blockchain-fundamentals | Comparing blockchains on fees, accounts, transactions and stablecoins against their coin price |
| protocol-fundamentals | Ranking protocols on fees, revenue and TVL; spotting weak usage |
| stablecoin-peg-review | Peg breaks, how long they lasted and what news came with them |
| tokenized-fund-landscape | Tokenized fund growth, yields against T-bills, shared service providers |
| exposure-scenario | "If issuer X fails, what is exposed?" |
| depin-economics | Whether DePIN networks earn more from customers than they pay in token rewards |
| token-unlocks | Coming token unlocks against supply and volume, and price moves around past ones |
| stablecoin-flows | Stablecoin minting and burning by coin and blockchain |
| asset-due-diligence | A standard checklist write-up on one token, with red flags |
| positioning-and-leverage | Futures, funding and product flows: real buying or leverage? |
| holder-concentration | Whale and exchange holdings, and how they are changing |
| governance-watch | Live protocol votes and what they change |
| regulatory-watch | New rules and enforcement mapped to covered assets |
| weekly-sector-recap | The weekly market note across the covered universe |
| value-capture-and-buybacks | Whether protocol revenue reaches token holders, against unlocks; price-to-fees |
| treasury-companies | Listed companies holding crypto: mNAV, debt, buying or selling |
| tokenization-landscape | The whole tokenized real-world asset market and its perpetual futures |
| activity-quality-check | Raw against adjusted activity, run before quoting usage |
| staking | Staked share, real yield, validator concentration, liquid staking discounts, restaking and slashing |
| tokenization-competitors | Launches, market share and moves by other issuers in tokenization |
| top-of-mind | What is heating up across the themes in themes.yaml, and candidate new themes |
| management-brief | A short dated summary for senior management, built from other skills' results |

Each `SKILL.md` has frontmatter (`name`, `description`), then: when to use it, steps with tool calls, what to output, and checks before answering.

`system_prompt.md` holds the rules that apply to every answer.

`themes.yaml` lists the top-of-mind themes, kept by the research team.

`DATA_AND_TOOLS.md` lists, for every skill, the tools it uses and the data those tools need. `data_points.csv` is the same need as a checklist of 72 data points, to fill in with vendor and availability.
