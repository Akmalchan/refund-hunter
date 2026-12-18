![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

# ✈️ Refund Hunter: a courtroom of AI agents that gets your flight money back

**Paste your airline's cancellation email. Get cash, not a voucher.**

Airlines answer cancellations with "weather" and a travel voucher. Most of the time that's not what the law says:

- 🇺🇸 Since **Oct 28, 2024** the US DOT **automatic refund rule (14 CFR Part 260)** says a cancelled flight, or a 3+ h (domestic) / 6+ h (international) change you don't accept, means an **automatic cash refund** to your card. The cause doesn't matter, weather included.
- 🇪🇺 🇬🇧 🇨🇦 **EU261 / UK261 / Canada APPR** add **€250–600 / £220–520 / CAD 400–1000** compensation, unless the airline can prove truly extraordinary conditions such as real severe weather.

Refund Hunter turns that into a one-message workflow in **ASI:One**: a network of **9 Fetch.ai uAgents** (3 of them bought on the Winterhack marketplace) that collects evidence, argues with the airline, gets a neutral ruling, and hands you a ready-to-send claim.

> **Try it:** open the agent in ASI:One / Agentverse and paste:
> *"United cancelled my flight UA 1234 SFO to JFK on Dec 14 at 6pm because of weather and offered me a $200 travel voucher. My ticket was $389."*

---

## 🏛️ The flight court (what happens in ~60 seconds)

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
- Non-blocking orchestration: the case runs as a background task, so replies from bought agents keep flowing in while the court is in session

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
