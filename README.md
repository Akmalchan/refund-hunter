![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)
![agents](https://img.shields.io/badge/agents-9-ff4a14)
![marketplace](https://img.shields.io/badge/bought%20on%20marketplace-3%20agents%20%C2%B7%203%20sellers-c6f432)
![rulebooks](https://img.shields.io/badge/rulebooks-US%20%C2%B7%20EU%20%C2%B7%20UK%20%C2%B7%20CA-0d0d0c)
![payments](https://img.shields.io/badge/Fetch%20Payment%20Protocol-live-3D8BD3)

# ✈️ Refund Hunter

### A courtroom of 9 Fetch.ai agents that turns an airline's voucher into the cash you're legally owed.

**$200 voucher → $389 cash. One message in ASI:One. ~70 seconds.**

| 🎥 [Demo video](https://www.loom.com/share/3b11219c7df649059b78ed8bd8ef3ef2) | 💬 [Live ASI:One case (shared chat)](https://asi1.ai/shared-chat/be8051cd-9beb-4207-8925-b587649242ec) | 🤖 [Agentverse profile](https://agentverse.ai/agents/details/agent1qt5t8qra6088d0hh32r04r4xmtjth9j7qy9pslvrequu88r6zkppsasmvwq/profile) | 🌐 [Landing page](site/index.html) |
|---|---|---|---|

![Refund Hunter landing page](docs/landing.png)

---

## 💥 Why this matters

Every cancelled flight comes with the same script: *"due to weather"* plus a travel voucher. Since **Oct 28, 2024** that script is often illegal in the US:

- 🇺🇸 **14 CFR Part 260 (US DOT automatic refund rule):** a cancelled flight, or a 3h+ domestic / 6h+ international change you don't accept, means an **automatic cash refund** to your original payment within **7 business days** (card). **The cause doesn't matter, weather included.**
- 🇪🇺 🇬🇧 🇨🇦 **EU261 / UK261 / Canada APPR** add **€250–600 / £220–520 / CAD 400–1,000** in compensation, unless the airline can prove truly extraordinary conditions, like real severe weather.

Airlines win because passengers don't know the rules and can't check the sky. **Refund Hunter knows the rules and checks the sky.**

## 🏆 What makes it different

| | Typical "AI refund bot" | ✈️ Refund Hunter |
|---|---|---|
| Architecture | one prompt, one LLM | **9 cooperating uAgents** with typed protocols |
| Evidence | trusts the airline's excuse | pulls **official METAR** at both airports at departure time and **busts fake weather excuses** |
| Law | LLM guesses | **deterministic rules engine**: same facts, same answer, every time |
| Privacy | sends your email to an LLM | **Redactor agent masks email, phone, booking code first** |
| Pressure test | none | **3-round agent-vs-agent negotiation** against a stubborn airline agent |
| Verdict | a chatbot opinion | **independent Ombudsman agent** issues a binding-style ruling |
| UX | wall of text | **live courtroom stream** + interactive card + 🎅 voice verdict |
| Business model | subscription | **free unless you win**, success fee via **Fetch Payment Protocol** |
| Ecosystem | built alone | **3 agents bought from 3 different marketplace sellers**, called live on every case |

> **Try it:** in [ASI:One](https://asi1.ai) start a new chat with **@refund-hunter** and paste your airline's cancellation email (or: *"United cancelled my flight UA 1234 SFO to JFK on Dec 14 at 6pm because of weather and offered me a 200 dollar travel voucher. My ticket was 389 dollars."*)

---

## 🎯 Built for the judging rubric

| Criterion | How Refund Hunter delivers | Proof in code |
|---|---|---|
| 💼 **Hireability: a real product** | Solves a concrete, recurring, money-on-the-table problem for every flyer. Clear user, clear outcome (cash), clear revenue (success fee). Ships today in ASI:One with zero install. | [`hunt()`](https://github.com/Akmalchan/refund-hunter/blob/main/refund_hunter.py#L175) end-to-end case pipeline |
| ⚙️ **Functionality: it actually works** | Live end-to-end runs in ASI:One: real METAR pulled, rules evaluated, 3 negotiation rounds, ruling, letter, card, voice, payment request. See the [shared chat](https://asi1.ai/shared-chat/be8051cd-9beb-4207-8925-b587649242ec). | [`fetch_weather()`](https://github.com/Akmalchan/refund-hunter/blob/main/rh_core.py#L48) · [`evaluate()`](https://github.com/Akmalchan/refund-hunter/blob/main/rh_core.py#L116) |
| 🧠 **Fetch.ai tech depth** | Chat Protocol, **Payment Protocol (seller role)**, interactive **ReviewCardPayload** cards, 3 custom typed protocols, `send_and_receive` agent-to-agent calls, mailbox + Almanac, ASI:One LLM, 3 marketplace agents | [`payment protocol`](https://github.com/Akmalchan/refund-hunter/blob/main/refund_hunter.py#L38) · [`card`](https://github.com/Akmalchan/refund-hunter/blob/main/refund_hunter.py#L316) · [`custom protocols`](https://github.com/Akmalchan/refund-hunter/blob/main/rh_agents.py#L29) |
| ✨ **UX** | One message in, live courtroom streamed out step by step, one clean card with the amount, 🎅 "Read it to me" voice, one-tap "I got paid" | [`LIVE_STEPS`](https://github.com/Akmalchan/refund-hunter/blob/main/refund_hunter.py#L81) · [`Runware TTS`](https://github.com/Akmalchan/refund-hunter/blob/main/refund_hunter.py#L348) |
| 🚀 **Innovation** | First agent "court" for passenger rights: adversarial agent-vs-agent negotiation + independent ombudsman + hard physical evidence (aviation weather) to falsify the airline's excuse | [`ask_desk()`](https://github.com/Akmalchan/refund-hunter/blob/main/refund_hunter.py#L140) · [`ask_ombudsman()`](https://github.com/Akmalchan/refund-hunter/blob/main/refund_hunter.py#L155) |

---

## 🏛️ The flight court (what happens in ~70 seconds, streamed live into the chat)

```mermaid
flowchart LR
    U[🧑 You in ASI:One] --> H[✈️ Refund Hunter<br/>orchestrator]
    H --> R[🔒 Need-to-Know Redactor<br/><i>bought · nianniaw</i>]
    H --> J[⚖️ Rules judge<br/>DOT · EU261 · UK261 · APPR]
    H --> W[🌧️ Weather Witness<br/>origin + destination METAR]
    H --> L[🌦️ Current Weather Data<br/><i>bought · dbakhru</i>]
    H --> F[✅ FactPulse<br/><i>bought · msmolkin</i>]
    H <-->|3 rounds| A[✈️ Airline Claims Desk]
    H --> O[🏛️ Flight Ombudsman<br/>neutral ruling]
    H --> P[💳 Fetch Payment Protocol<br/>pay only if you win]
    H --> S[🎅 Santa voice verdict<br/>Runware TTS]
```

1. **🔒 Privacy shield.** Your email goes through the *Need-to-Know Redactor* agent, plus a local scrubber, so names, emails, phones and booking codes are masked before any LLM sees them.
2. **⚖️ Rules judge.** A **deterministic** engine (no LLM) checks US DOT Part 260, EU261, UK261 and Canada APPR. Same facts, same answer, every time.
3. **🌧️ Weather Witness.** It pulls the **official METAR** observations (aviationweather.gov / NOAA) for the **origin and destination airports at departure time, including past dates**, and classifies them CLEAR / MARGINAL / SEVERE. This is what busts a fake "weather" excuse.
4. **🌦️ + ✅ Cross-checks.** The bought *Current Weather Data* agent reports live conditions for your rebooking, and *FactPulse* fact-checks the airline's stated reason.
5. **🥊 3-round negotiation.** Refund Hunter argues agent-to-agent with a stubborn **Airline Claims Desk** agent: it offers a voucher, raises it with miles, questions the evidence, and folds only when shown the right regulation and the METAR.
6. **🏛️ Ombudsman ruling.** A separate neutral judge agent reads the evidence, the regulation and the full transcript, and issues a ruling and award.
7. **📝 Claim letter + next steps.** You get a firm letter citing the exact rule, the weather evidence and a 14-day deadline, plus the DOT complaint link if the airline stalls.
8. **💳 Pay only if you win.** Tap **💸 I got paid** and Refund Hunter sends a 1 FET success-fee request through the **Fetch.ai Agent Payment Protocol** (test funds). Before that, it's free.
9. **🎅 "Read it to me".** An interactive card button returns Santa reading your verdict aloud (Runware TTS).

### Example output (real run)

> ## 💵 You're owed: **$389 cash refund**
> 🏛️ **Ombudsman ruling: PASSENGER**, award $389. *Under 14 CFR Part 260 the airline must give an automatic cash refund for a cancelled flight regardless of cause. The METAR shows clear conditions at both origin and destination…*
>
> ☀️ Origin KSFO → **CLEAR** `METAR KSFO 140256Z 19003KT 10SM CLR 11/02 A3030…`
> ☀️ Destination KJFK → **CLEAR** `METAR KJFK 140251Z 17003KT 10SM SCT140 BKN250…`
>
> ✈️ **Airline (R1):** …we can offer a $200 travel voucher as a gesture of goodwill.
> 🧑‍⚖️ **Refund Hunter (R2):** No voucher. 14 CFR Part 260… Real METAR at both airports: CLEAR.
> ✈️ **Airline (R3):** We have reviewed the METAR data… we are processing your $389 refund. ✅

---

## 🤖 Agents

| Agent | Role | Address |
|---|---|---|
| ✈️ **Refund Hunter** (ASI:One, mailbox) | Orchestrator, chat + payment protocols, cards | [`agent1qt5t8qra6088d0hh32r04r4xmtjth9j7qy9pslvrequu88r6zkppsasmvwq`](https://agentverse.ai/agents/details/agent1qt5t8qra6088d0hh32r04r4xmtjth9j7qy9pslvrequu88r6zkppsasmvwq/profile) |
| 🌧️ Weather Witness | METAR evidence service (custom protocol) | `agent1qfktvp4e6ysd2cvh8ezrv2tgklpgv5quhmya45vahlfynxnphpu06cakxmw` |
| ✈️ Airline Claims Desk | Simulated airline counterparty (custom protocol) | `agent1qf7y7qkwfekhznfq4ctpntwtdsfvfcq8vmlytqntpvurxwzu797fzlwgwfd` |
| 🏛️ Flight Ombudsman | Neutral ruling (custom protocol) | `agent1qwxtdgpk7ku6euschhyqery0dl0zq5xkj2vdrxu3lugq7fkmuss7cs44zdh` |

### 🛒 Built on the Winterhack marketplace (bought, called agent-to-agent via Chat Protocol)

| Agent | Seller | Used for |
|---|---|---|
| 🔒 Need-to-Know Redactor | nianniaw | masks personal data before any LLM call |
| 🌦️ Current Weather Data | dbakhru | live airport conditions for rebooking |
| ✅ FactPulse | msmolkin | fact-checks the airline's stated reason |

Thanks to all three builders. 🙏

## 🧠 Fetch.ai tech used

- **uAgents** with **Chat Protocol** (ASI:One-compatible), **Agent Payment Protocol** (seller role: `RequestPayment` → `CommitPayment` → `CompletePayment`), **interactive cards** (`ReviewCardPayload` + CTA buttons)
- Custom typed agent-to-agent protocols: `WeatherRequest/WeatherReport`, `ClaimMessage/DeskReply`, `OmbudsmanCase/OmbudsmanRuling`, all with `send_and_receive`
- **Agentverse mailbox** + Almanac registration, published manifests
- **ASI:One LLM** (`asi1-mini`) for extraction, negotiation, ruling and letter writing
- **Live courtroom streaming:** every step (case opened → data masked → weather checked → law → 3 rounds → ruling) is pushed to the user as its own ASI:One message the moment it happens, via `ctx.send` mid-handler
- **Inline agent-to-agent calls** with `ctx.send_and_receive`, so bought marketplace agents answer inside the same case run; the ombudsman and the claim letter run in parallel with `asyncio.gather`

## 📈 Built to scale

Refund Hunter is a **network of independent agents**, not a monolith, so every piece scales and swaps on its own:

- **Horizontally scalable by design.** Every specialist (witness, desk, ombudsman) is a stateless uAgent behind a typed protocol. Run 1 or 100 of each behind the same address scheme; the orchestrator just fans out with `send_and_receive`.
- **Pluggable evidence.** The Weather Witness speaks a typed `WeatherRequest/WeatherReport` contract. Any new evidence agent (flight status, ATC delay programs, crew-timeout data) drops in with the same pattern, no orchestrator rewrite.
- **Pluggable law.** The rules engine is deterministic and data-driven: adding a jurisdiction is adding a rule table, not retraining a model. 4 rulebooks today.
- **Marketplace-native.** Refund Hunter already composes agents from 3 independent sellers. It can **buy** new capabilities from the Agentverse marketplace as they appear, and **sell** its own sub-agents (Weather Witness, Ombudsman) to other builders.
- **Privacy-first pipeline.** Personal data is masked by a dedicated agent before any LLM call, so the system can grow into regulated use cases without re-architecting.
- **Monetized from day one.** Success fees settle agent-to-agent through the Fetch.ai Payment Protocol: no checkout page, no Stripe integration, no user accounts.

## 🗺️ Roadmap: where this goes next

| Phase | What ships | Why it's a straight line from today's code |
|---|---|---|
| **Now ✅** | US DOT, EU261, UK261, Canada APPR · METAR evidence · 3-round negotiation · ruling · claim letter · voice · Payment Protocol | Live on Agentverse + ASI:One |
| **Next** | 📧 **Gmail inbox agent:** auto-detects cancellation emails and opens the case for you · 📤 sends the claim letter to the airline's claims address · ⏰ follow-up agent that escalates to DOT on day 8 | Same Chat Protocol pattern as the bought agents; letter already generated |
| **Then** | 🧳 Lost/delayed baggage (Montreal Convention), 🚆 rail (EU rail passenger rights), 🏨 hotel and travel-insurance claims | New rule tables + new evidence agents, same court |
| **Scale** | 🏢 **B2B:** travel agencies, corporate travel desks and credit-card benefit programs run Refund Hunter for all their travelers · 🌍 more jurisdictions (Brazil, Turkey, India, Israel all have passenger-rights laws) | Agents are stateless and parallel; jurisdictions are data |
| **Platform** | ⚖️ **Consumer-rights court as a service:** the same witness → negotiation → ombudsman pattern for subscriptions, deliveries, bank fees, utility outages | The court is generic; only the rulebook and witnesses change |

## 💰 Business model

- **Free unless you win.** Users pay nothing upfront. After the airline pays, they tap **💸 I got paid** and settle a small success fee via the Fetch.ai Payment Protocol ([`RequestPayment`](https://github.com/Akmalchan/refund-hunter/blob/main/refund_hunter.py#L354)).
- **Aligned incentives.** Refund Hunter only earns when the passenger gets their money, so the agents are built to win, not to upsell.
- **Near-zero marginal cost.** A full case is a handful of small LLM calls plus free public aviation weather data. Margins grow with volume.
- **Marketplace revenue.** Specialist sub-agents (Weather Witness, Ombudsman) can be listed and sold to other builders on Agentverse.

---

## 🚀 Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in keys + seeds
python rh_agents.py witness &
python rh_agents.py desk &
python rh_agents.py ombudsman &
python refund_hunter.py   # then connect its mailbox via the Agentverse inspector link it prints
```

## ⚠️ Notes

- The Airline Claims Desk is a **simulated** airline, a sparring partner that shows the arguments you'll face. The real deliverable is the claim letter and evidence you send to the actual airline.
- Guidance, not legal advice. Rules are encoded as of Dec 2026; the DOT rule covers flights to/from/within the US.

Built solo at **AgentVerse Winterhack** (Crewbase Collective × Finch.AI × Fetch.ai), Dec 18, 2026. 🎄
