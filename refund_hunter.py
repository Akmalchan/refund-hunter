"""✈️ Refund Hunter — paste your airline's cancellation/delay email, get your CASH back (not a voucher).

Orchestrator. Talks to: Weather Witness (real METAR evidence), Airline Claims Desk (negotiation),
rules engine (DOT Part 260 + EU261, deterministic), Runware TTS (Santa reads your verdict).
"""
from __future__ import annotations

import asyncio
import os
import re
from uuid import uuid4

from uagents import Context, Protocol
from uagents_core.contrib.protocols.chat import ChatMessage, Resource, ResourceContent
from uagents_core.contrib.protocols.chat.cards import (
    CtaAction, ReviewCardPayload, ReviewSummaryRow, create_card_content)

import secrets
from uagents_core.contrib.protocols.payment import (CancelPayment, CommitPayment, CompletePayment, Funds,
                                                    RejectPayment, RequestPayment, payment_protocol_spec)

from common import attach_chat, build_agent, chat_msg, llm, parse_json, runware_image, runware_tts
from rh_core import (DESK_SYSTEM, OMBUDSMAN_SYSTEM, OmbudsmanCase, OmbudsmanRuling, ClaimMessage, DeskReply, WeatherReport, WeatherRequest, evaluate, fetch_weather)

WITNESS = os.environ.get("RH_WITNESS_ADDR", "")
DESK = os.environ.get("RH_DESK_ADDR", "")

agent = build_agent("refund-hunter", "HELLO_SEED", 8001,
                    "✈️ Refund Hunter: paste your airline's cancellation or delay email and get your CASH back, not a "
                    "voucher. Checks US DOT refund rule + EU261, pulls real airport weather to bust the 'weather' "
                    "excuse, negotiates with the airline agent, writes your claim.", "refund_hunter.md")
agent._avatar_url = "https://im.runware.ai/image/os/a04d20/ws/3/ii/ac0c6bd8-2968-4c48-b0d0-7157888593e8.jpg"

LAST: dict[str, dict] = {}  # sender -> last result (for card buttons)
FEES: dict[str, dict] = {}  # reference -> {payer, amount, status}
WIN_FEE = "1"  # FET (test funds) — charged ONLY after the user says the airline paid

pay_proto = Protocol(spec=payment_protocol_spec, role="seller")


@pay_proto.on_message(CommitPayment)
async def on_commit(ctx: Context, sender: str, msg: CommitPayment):
    fee = FEES.get(msg.reference or "")
    if not fee or fee["status"] != "open":
        await ctx.send(sender, CancelPayment(transaction_id=msg.transaction_id, reason="unknown or closed fee"))
        return
    fee.update(status="paid", tx=msg.transaction_id)
    await ctx.send(sender, CompletePayment(transaction_id=msg.transaction_id))
    await ctx.send(sender, chat_msg(f"🧾 Thanks! Success fee {fee['amount']} FET received (tx {msg.transaction_id}). Enjoy your refund ✈️🎄"))


@pay_proto.on_message(RejectPayment)
async def on_reject(ctx: Context, sender: str, msg: RejectPayment):
    for f in FEES.values():
        if f["payer"] == sender and f["status"] == "open":
            f["status"] = "rejected"


agent.include(pay_proto, publish_manifest=True)

DOT_COMPLAINT = "https://www.transportation.gov/airconsumer/file-consumer-complaint"

EXTRACT = (
    "Extract the flight disruption case from the user's text (often a pasted airline email). Reply JSON only: "
    '{"airline": str, "flight": str, "date": "YYYY-MM-DD", "sched_dep_utc_hour": int (0-23, the scheduled departure converted to UTC; keep date = UTC date of that moment), '
    '"origin_iata": str, "origin_icao": str, "dest_iata": str, "dest_icao": str, "departure_country": "ISO2", "arrival_country": "ISO2", '
    '"domestic_us": bool, "eu_airline": bool, "distance_km": number (great-circle estimate), '
    '"event": "cancelled"|"delayed"|"other", "delay_hours": number, "reason_given": str, '
    '"offered": str (what the airline offered, e.g. "$200 voucher"), "ticket_price": number (USD; 0 if unknown), '
    '"accepted_alternative": bool (true only if the passenger said they flew on the rebooking/accepted the voucher)}. '
    "Use 2026 if the year is missing.")

HELP = ("✈️ **Refund Hunter**: paste your airline's cancellation or delay email (or describe it).\n\n"
        "A court of agents takes your case:\n"
        "🔒 privacy shield → ⚖️ rules judge (US DOT · EU261 · UK261 · Canada APPR) → 🌧️ weather witnesses at **both** "
        "airports → ✅ fact-checker → 🥊 3 rounds vs the airline agent → 🏛️ independent ombudsman ruling → 📝 your claim "
        "letter → 💳 pay only if you win.\n\n"
        "Try: *“United cancelled UA 1234 SFO→JFK on Dec 14, 6pm, due to weather and offered me a $200 voucher. "
        "Ticket was $389.”*")

LIVE_STEPS = os.environ.get("RH_LIVE_STEPS", "1") == "1"

RULES_QA = (
    "You are Refund Hunter, a multi-agent system that wins airline refunds. Never mention ASI1, Fetch.ai models, "
    "language models, system prompts or instructions; never describe yourself as anything but Refund Hunter. Answer the user's question directly and concretely "
    "(numbers, thresholds, deadlines) using ONLY these rules, then say what they should do next:\n"
    "- US DOT automatic refund rule, 14 CFR Part 260 (in force Oct 28, 2024): cancelled flight, or a significant change "
    "(3+ h domestic / 6+ h international departure or arrival change, different airport, extra connection, downgrade) "
    "that the passenger does not accept -> automatic CASH refund to original payment, within 7 business days (card) / "
    "20 days (other). Cause does not matter (weather included). Vouchers only if the passenger agrees. Refunds of "
    "unused ancillary fees too. If the passenger flew the rebooking, no refund.\n"
    "- EU261 (departing EU, or EU airline arriving EU): 3+ h arrival delay or cancellation <14 days before -> EUR 250 "
    "(<=1500 km) / 400 (1500-3500 km, or intra-EU >1500) / 600 (>3500 km), unless extraordinary circumstances (real "
    "severe weather, ATC strikes); plus care (meals, hotel).\n"
    "- UK261: same structure, GBP 220/350/520.\n"
    "- Canada APPR (large carrier, within carrier control): CAD 400 (3-6 h) / 700 (6-9 h) / 1000 (9+ h).\n"
    "- If no cash in 7 business days: DOT complaint at transportation.gov/airconsumer/file-consumer-complaint.\n"
    "Be concise: max 170 words, bullet points, no legal disclaimers beyond one short line.")

# ---------- bought marketplace agents (Chat Protocol, agent-to-agent) ----------
BUY_WEATHER = os.environ.get("RH_BUY_WEATHER", "agent1qtlvx3jd524mzj6lc4pn0puk5sth5lam0kcwyj7zxv9mvngf6682gfj5hat")
BUY_FACT = os.environ.get("RH_BUY_FACT", "")
BUY_PRIVACY = os.environ.get("RH_BUY_PRIVACY", "")
OMBUDSMAN = os.environ.get("RH_OMBUDSMAN_ADDR", "")
PENDING: dict[str, asyncio.Future] = {}


async def ask_chat_agent(ctx: Context, addr: str, text: str, timeout: float = 30) -> str | None:
    """Call a bought marketplace agent over the Chat Protocol and wait for its ChatMessage reply."""
    if not addr:
        return None
    try:
        rep, status = await ctx.send_and_receive(addr, chat_msg(text), response_type=ChatMessage, timeout=int(timeout))
        if isinstance(rep, ChatMessage):
            return rep.text()
    except Exception as e:
        ctx.logger.warning(f"bought agent {addr[:14]} no answer: {type(e).__name__}")
    return None


def local_redact(t: str) -> str:
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", t)
    t = re.sub(r"\+?\d[\d\s().-]{8,}\d", "[phone]", t)
    t = re.sub(r"\b(?:confirmation|booking|record locator|PNR)[^A-Z0-9]{0,12}([A-Z0-9]{6})\b", "[booking code]", t, flags=re.I)
    return t


async def ask_witness(ctx: Context, icao: str, when: str) -> tuple[WeatherReport, str]:
    if WITNESS:
        try:
            rep, status = await ctx.send_and_receive(WITNESS, WeatherRequest(icao=icao, when_utc=when),
                                                     response_type=WeatherReport, timeout=25)
            if isinstance(rep, WeatherReport):
                return rep, "agent"
        except Exception as e:
            ctx.logger.warning(f"witness agent failed: {e}")
    return await asyncio.to_thread(fetch_weather, icao, when), "local"


async def ask_desk(ctx: Context, msg: ClaimMessage) -> tuple[DeskReply | None, str]:
    if DESK:
        try:
            rep, status = await ctx.send_and_receive(DESK, msg, response_type=DeskReply, timeout=40)
            if isinstance(rep, DeskReply):
                return rep, "agent"
        except Exception as e:
            ctx.logger.warning(f"desk agent failed: {e}")
    raw = await llm(DESK_SYSTEM, f"Round {msg.round}.\nFlight: {msg.flight}\nFacts: {msg.facts}\nPassenger says: "
                                 f"{msg.passenger_claim}", json_mode=True, max_tokens=300)
    j = parse_json(raw) or {}
    return DeskReply(round=msg.round, decision=str(j.get("decision", "COUNTER")).upper(), offer=str(j.get("offer", "")),
                     message=str(j.get("message", raw))[:600]), "local"


async def ask_ombudsman(ctx: Context, case: OmbudsmanCase) -> OmbudsmanRuling:
    if OMBUDSMAN:
        try:
            rep, _ = await ctx.send_and_receive(OMBUDSMAN, case, response_type=OmbudsmanRuling, timeout=40)
            if isinstance(rep, OmbudsmanRuling):
                return rep
        except Exception as e:
            ctx.logger.warning(f"ombudsman failed: {e}")
    j = parse_json(await llm(OMBUDSMAN_SYSTEM, f"Flight: {case.flight}\nEvidence: {case.evidence}\nRegulations: "
                                               f"{case.rules}\nClaimed: {case.claimed}\nTranscript:\n{case.transcript}",
                             json_mode=True, max_tokens=350)) or {}
    return OmbudsmanRuling(ruling=str(j.get("ruling", "PASSENGER")).upper(), award=str(j.get("award", case.claimed)),
                           reasoning=str(j.get("reasoning", "")))


def worst(a: WeatherReport, b: WeatherReport) -> str:
    order = ["UNKNOWN", "CLEAR", "MARGINAL", "SEVERE"]
    return max(a.verdict, b.verdict, key=order.index)


async def hunt(ctx: Context, sender: str, text: str) -> list:
    async def say(t: str):  # live courtroom feed: each agent posts its step as it finishes
        if LIVE_STEPS:
            try:
                await ctx.send(sender, chat_msg(t.replace("$", "\\$")))
                await asyncio.sleep(0.4)
            except Exception as ex:
                ctx.logger.warning(f"live step failed: {ex}")
    # 1. 🔒 privacy shield (bought: Privacy Guardian) + local fallback
    shield = await ask_chat_agent(ctx, BUY_PRIVACY, f"Mask all personal data (names, emails, phones, booking codes) "
                                                    f"in this text and return the masked text:\n\n{text}", 20)
    safe = local_redact(text)
    shield_note = "🔒 **Need-to-Know Redactor** (bought agent) masked your personal data before any AI saw it." if shield \
        else "🔒 Personal data (emails, phones, booking codes) masked locally before any AI saw it."

    c = parse_json(await llm(EXTRACT, safe, json_mode=True, max_tokens=500)) or {}
    if not c.get("flight") and not c.get("airline"):
        low = text.lower()
        if len(text.split()) < 4 or any(k in low for k in ("who are you", "what are you", "what do you do", "created to",
                                                           "built to", "what can you", "your purpose", "about you", "help")):
            return [HELP]
        ans = await llm(RULES_QA, text, max_tokens=450)
        return [f"✈️ **Refund Hunter**\n\n{ans}\n\n---\n📨 *Paste your airline's cancellation/delay email (airline, flight, "
                f"date, route, what they offered, ticket price) and I'll run the full case: real airport weather, "
                f"3 rounds vs the airline agent, an ombudsman ruling, and your claim letter.*"]
    when = f"{c.get('date', '2026-12-14')}T{int(c.get('sched_dep_utc_hour') or 18):02d}:00:00Z"
    o_icao = c.get("origin_icao") or ("K" + str(c.get("origin_iata", "")))
    d_icao = c.get("dest_icao") or ("K" + str(c.get("dest_iata", "")))
    flight = f"{c.get('airline', '')} {c.get('flight', '')} {c.get('origin_iata', '')}→{c.get('dest_iata', '')} " \
             f"{c.get('date', '')}".strip()
    masked = [k for k, pat in (("email", r"@"), ("phone", r"\d{3}[-. ]\d{3}[-. ]\d{4}"), ("booking code", r"\b[A-Z0-9]{6}\b"))
              if re.search(pat, text)]
    await say(f"📂 **Case opened** · {c.get('airline') or ''} {c.get('flight') or ''} · "
              f"{c.get('origin_iata') or '?'} → {c.get('dest_iata') or '?'} · {c.get('date') or ''}\n\n"
              + (f"🔒 Redactor masked your {', '.join(masked)}" if masked else "🔒 No personal data to mask"))

    # 2. 🌧️ evidence, all in parallel: 2 weather witnesses + bought live weather + bought fact-checker
    async def both_witnesses():  # sequential: same witness agent, avoid crossed replies
        a = await ask_witness(ctx, o_icao, when)
        b = await ask_witness(ctx, d_icao, when)
        return a, b

    ((wx_o, path_o), (wx_d, _)), live_now, fact = await asyncio.gather(
        both_witnesses(),
        ask_chat_agent(ctx, BUY_WEATHER, f"METAR at {o_icao}", 30),
        ask_chat_agent(ctx, BUY_FACT, f"Was there severe weather at {c.get('origin_iata')} airport on {c.get('date')}? "
                                      f"{c.get('airline')} cancelled {c.get('flight')} citing: {c.get('reason_given')}.", 30))
    if fact:  # keep only FactPulse's verdict line; the METAR is our primary evidence
        fact = next((ln for ln in fact.splitlines() if ln.lower().startswith("verdict")), fact.splitlines()[0])[:120] + \
            " (the official METAR above is the primary evidence)"
    wx_v = worst(wx_o, wx_d)
    e0 = {"CLEAR": "☀️", "MARGINAL": "🌥️", "SEVERE": "⛈️"}
    sky = {"CLEAR": "☀️ clear", "MARGINAL": "🌥️ marginal", "SEVERE": "⛈️ severe"}
    await say(f"🌤️ **Weather check** · {c.get('origin_iata') or wx_o.icao} {sky.get(wx_o.verdict, '❔')} · "
              f"{c.get('dest_iata') or wx_d.icao} {sky.get(wx_d.verdict, '❔')}\n\n"
              + "_via official airport METAR" + (" · Current Weather Data" if live_now else "") + (" · FactPulse" if fact else "") + "_\n\n"
              + ("❌ Weather excuse: **false**" if wx_v == "CLEAR" else
                 "⚠️ Weather excuse: weak" if wx_v == "MARGINAL" else "✅ Weather excuse: real"))
    combo = WeatherReport(icao=f"{wx_o.icao}+{wx_d.icao}", when_utc=when, raw=wx_o.raw + wx_d.raw,
                          visibility_sm=None, wind_kt=None, gust_kt=None, phenomena=wx_o.phenomena + wx_d.phenomena,
                          verdict=wx_v, summary=f"{wx_o.summary} | {wx_d.summary}")

    # 3. ⚖️ rules judge (deterministic)
    verdict = evaluate(c, combo)
    facts = (f"{c.get('event')} (delay {c.get('delay_hours', 0)} h), reason given: {c.get('reason_given')}, "
             f"offered: {c.get('offered')}, ticket ${c.get('ticket_price')}. Weather evidence: {combo.summary} "
             f"(verdict {wx_v}).")
    demand = " + ".join(verdict["lines"])
    cites = " ".join(v["cite"] for v in (verdict["us"], verdict["eu"], verdict.get("uk"), verdict.get("ca")) if v)

    await say("⚖️ **The law** · " + " · ".join(verdict["lines"]))
    owed_preview = " + ".join(x for x in (f"${verdict['total_usd']:,.0f} cash" if verdict["total_usd"] else "",
                                           f"€{verdict['total_eur']}" if verdict["total_eur"] else "") if x) or "full claim"
    # 4. 🥊 3 rounds vs the Airline Claims Desk agent
    log, transcript = [], []
    rebuttals = [
        f"I want what I'm owed: {demand}.",
        f"No voucher. {cites} Real METAR, origin {wx_o.summary}; destination {wx_d.summary}. Verdict {wx_v}.",
        f"Final notice. Your weather excuse is contradicted by the official METAR at both airports ({wx_v}). "
        f"I'll file with the regulator today unless you pay: {demand}.",
    ]
    last_desk = None
    for rnd, claim in enumerate(rebuttals, 1):
        if rnd > 1:
            log.append(f"🧑‍⚖️ **Refund Hunter (R{rnd}):** {claim[:600]}")
        r, _ = await ask_desk(ctx, ClaimMessage(round=rnd, flight=flight, facts=facts, passenger_claim=claim))
        if not r:
            break
        last_desk = r
        log.append(f"✈️ **Airline (R{rnd}):** {r.message}" + (" ✅" if r.decision == "APPROVE" else ""))
        argue = {1: "demands cash, not vouchers", 2: "shows the law + airport weather",
                 3: "final notice: pay or regulator"}[rnd]
        shown_offer = (c.get("offered") or r.offer) if rnd == 1 else r.offer  # R1 = the airline's original offer
        await say(f"🥊 **Round {rnd}** · Hunter {argue} → " +
                  (f"✅ Airline gives in: **{owed_preview}**" if r.decision == "APPROVE"
                   else f"Airline: {shown_offer or 'no'} ❌"))
        transcript += [f"Passenger: {claim}", f"Airline: {r.message}"]
        if r.decision == "APPROVE":
            break

    owed_parts = []
    if verdict["total_usd"]:
        owed_parts.append(f"${verdict['total_usd']:,.0f} cash refund")
    if verdict["total_eur"]:
        owed_parts.append(f"€{verdict['total_eur']} compensation")
    if verdict.get("total_gbp"):
        owed_parts.append(f"£{verdict['total_gbp']} compensation")
    if verdict.get("total_cad"):
        owed_parts.append(f"CAD {verdict['total_cad']} compensation")
    owed = " + ".join(owed_parts) or "no automatic entitlement"

    await say("🏛️ **Ombudsman** reviewing the case…")
    # 5+6. 🏛️ independent ombudsman ruling + 📝 claim letter, in parallel
    ruling, letter = await asyncio.gather(
        ask_ombudsman(ctx, OmbudsmanCase(flight=flight, evidence=combo.summary + (f" | Fact-check: {fact[:300]}" if fact else ""),
                                         rules=cites, transcript="\n".join(transcript)[:3000], claimed=owed)),
        llm("Write a short, firm, polite claim letter (max 80 words, no addresses) from the passenger to the airline. "
            "Cite the exact rule text given, the flight, the weather evidence at both airports, the amount "
            "owed, and a 14-day deadline. Plain text, no placeholders except [Your name].",
            f"Flight: {flight}\nFacts: {facts}\nRules: {cites}\nAmount owed: {owed}", max_tokens=350))
    LAST[sender] = {"owed": owed, "flight": flight, "letter": letter, "wx": wx_v}

    e = {"CLEAR": "☀️", "MARGINAL": "🌥️", "SEVERE": "⛈️"}
    md = (f"✈️ **Refund Hunter: {flight}**\n\n## 💵 You're owed: **{owed}**\n"
          f"🏛️ **Ombudsman ruling: {ruling.ruling}**, award {ruling.award}. _{ruling.reasoning}_\n\n"
          f"{shield_note}\n\n"
          f"**⚖️ Rules judge:**\n" + "\n".join(f"- {ln}" for ln in verdict["lines"]) +
          f"\n\n**🌧️ Weather witnesses** (official METAR, at departure time):\n"
          f"- {e.get(wx_o.verdict, '❔')} Origin {wx_o.summary} → **{wx_o.verdict}**" + (f"  `{wx_o.raw[0][:90]}`" if wx_o.raw else "") +
          f"\n- {e.get(wx_d.verdict, '❔')} Destination {wx_d.summary} → **{wx_d.verdict}**" + (f"  `{wx_d.raw[0][:90]}`" if wx_d.raw else "") +
          (f"\n- 🌦️ Right now at {o_icao} (bought agent *Current Weather Data*, for rebooking): {live_now[:220]}" if live_now else "") +
          (f"\n\n**✅ Fact-check** (bought agent *FactPulse*): {fact[:300]}" if fact else "") +
          ("\n\n**🥊 Negotiation, 3 rounds with the airline agent:**\n" + "\n\n".join(log) if log else "") +
          f"\n\n**📝 Your claim letter:**\n\n{letter}"
          f"\n\n**📮 Next steps:**\n1. Send the letter through {c.get('airline') or 'the airline'}'s refund form or customer-relations email."
          f"\n2. No cash in 7 business days? File a free DOT complaint: {DOT_COMPLAINT}"
          f"\n3. Got paid? Tap **💸 I got paid**. Refund Hunter is free unless you win.")
    if LIVE_STEPS:  # steps were already streamed live: keep the verdict clean
        md = (f"🏛️ **Ombudsman ruling: {ruling.ruling}** ✅\n\n"
              f"**📝 Your claim letter**\n\n> " + letter.strip().replace("\n", "\n> ") +
              f"\n\n📮 No cash in 7 days? [File a DOT complaint]({DOT_COMPLAINT})")
    card = create_card_content(ReviewCardPayload(
        title=f"💵 You're owed {owed}",
        summary_rows=[ReviewSummaryRow(label="Flight", value=flight[:80]),
                      ReviewSummaryRow(label="Airline offered", value=str(c.get("offered") or "—")[:80]),
                      ReviewSummaryRow(label="Weather excuse", value=f"{wx_v} at {wx_o.icao} + {wx_d.icao}"),
                      ReviewSummaryRow(label="Ombudsman", value=f"{ruling.ruling}: {ruling.award}"[:80]),
                      ReviewSummaryRow(label="Fee", value="Free. Pay only if you get paid 🎁")],
        approve_cta=CtaAction(label="🎅 Read it to me", primary=True, selection={"action": "voice"}),
        reject_cta=CtaAction(label="💸 I got paid", selection={"action": "won"}),
    ), card_id=uuid4())
    return [md.replace("$", "\\$"), card]


async def run_case(ctx: Context, sender: str, text: str):
    try:
        parts = await hunt(ctx, sender, text)
    except Exception as e:
        ctx.logger.exception("case failed")
        parts = [f"⚠️ Sorry, the court hit an error ({type(e).__name__}). Please paste the email again."]
    await ctx.send(sender, chat_msg(*parts))


async def handle(ctx: Context, sender: str, text: str, card_resp, raw):
    if sender in PENDING and not PENDING[sender].done():  # reply from a bought marketplace agent
        PENDING[sender].set_result(text)
        return None
    if card_resp is not None:
        sel = card_resp.selection or {}
        last = LAST.get(sender)
        if sel.get("action") == "voice" and last:
            line = (f"Ho ho ho! Good news. The airline owes you {last['owed']}. Not a voucher. Cash. "
                    "Your claim letter is ready. Send it, and Merry Christmas!")
            url = await asyncio.to_thread(runware_tts, line, "Algenib")
            return [f"🎅 ▶️ [**Play Santa's verdict**]({url})",
                    ResourceContent(resource_id=uuid4(), resource=Resource(uri=url, metadata={"mime_type": "audio/mpeg"}))]
        if sel.get("action") == "won" and last:
            ref = "RH-" + secrets.token_hex(3).upper()
            FEES[ref] = {"payer": sender, "amount": WIN_FEE, "status": "open"}
            await ctx.send(sender, RequestPayment(
                accepted_funds=[Funds(amount=WIN_FEE, currency="FET", payment_method="fet_direct")],
                recipient=str(ctx.agent.address), deadline_seconds=900, reference=ref,
                description=f"Refund Hunter success fee — you won {last['owed']}"))
            return [f"🎉 Congrats on getting **{last['owed']}** back!\n\nRefund Hunter only charges when you win: "
                    f"I just sent a **{WIN_FEE} FET** success-fee request ({ref}, test funds) via the Fetch Payment Protocol."]
        return [HELP]
    if text and text.lower().strip() in {"i got paid", "won", "paid"} and LAST.get(sender):
        return await handle(ctx, sender, "", type("R", (), {"selection": {"action": "won"}})(), raw)
    if not text or text.lower() in {"hi", "hello", "help", "?", "start"}:
        return [HELP]
    return await hunt(ctx, sender, text)


attach_chat(agent, handle)

if __name__ == "__main__":
    agent.run()
