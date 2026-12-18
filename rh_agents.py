"""Weather Witness + Airline Desk — the two counterpart agents Refund Hunter talks to.

python rh_agents.py witness   |   python rh_agents.py desk
"""
from __future__ import annotations

import asyncio
import sys

from uagents import Context, Protocol

from uagents import Agent
import os
from common import ROOT, llm


def build_agent(name, seed_env, port, description, readme):
    return Agent(name=name, seed=os.environ[seed_env], port=port, endpoint=[f"http://127.0.0.1:{port}/submit"],
                 description=description, readme_path=str(ROOT / "readmes" / readme), publish_agent_details=True)
from rh_core import OMBUDSMAN_SYSTEM, OmbudsmanCase, OmbudsmanRuling, DESK_SYSTEM as SYSTEM, ClaimMessage, DeskReply, WeatherReport, WeatherRequest, fetch_weather

ROLE = sys.argv[1]

if ROLE == "witness":
    agent = build_agent("weather-witness", "RH_WITNESS_SEED", 8051,
                        "🌧️ Weather Witness: real airport weather (METAR) for any airport and hour, incl. past days. "
                        "Proves or disproves an airline's 'weather' excuse. Agent-to-agent evidence service for "
                        "Refund Hunter.", "rh_witness.md")
    proto = Protocol(name="weather-witness", version="1.0")

    @proto.on_message(WeatherRequest, replies=WeatherReport)
    async def on_req(ctx: Context, sender: str, req: WeatherRequest):
        ctx.logger.info(f"weather request {req.icao} {req.when_utc} from {sender[:14]}")
        rep = await asyncio.to_thread(fetch_weather, req.icao, req.when_utc)
        await ctx.send(sender, rep)

    agent.include(proto, publish_manifest=True)

elif ROLE == "desk":
    agent = build_agent("airline-claims-desk", "RH_DESK_SEED", 8052,
                        "✈️ Airline Claims Desk (simulated): plays a stubborn airline customer-relations agent. Offers "
                        "vouchers first, cites weather, and only concedes cash when the passenger cites the right rule "
                        "with evidence. Sparring partner for Refund Hunter.", "rh_desk.md")
    proto = Protocol(name="airline-claims-desk", version="1.0")
    @proto.on_message(ClaimMessage, replies=DeskReply)
    async def on_claim(ctx: Context, sender: str, c: ClaimMessage):
        ctx.logger.info(f"claim round {c.round} for {c.flight}")
        from common import parse_json
        raw = await llm(SYSTEM, f"Round {c.round}.\nFlight: {c.flight}\nFacts: {c.facts}\nPassenger says: "
                                f"{c.passenger_claim}", json_mode=True, max_tokens=300)
        j = parse_json(raw) or {}
        await ctx.send(sender, DeskReply(round=c.round, decision=str(j.get("decision", "COUNTER")).upper(),
                                         offer=str(j.get("offer", "")), message=str(j.get("message", raw))[:600]))

    agent.include(proto, publish_manifest=True)
elif ROLE == "ombudsman":
    agent = build_agent("flight-ombudsman", "RH_OMBUDSMAN_SEED", 8053,
                        "🏛️ Flight Ombudsman: neutral judge agent. Reads the evidence, regulations (DOT Part 260, EU261, "
                        "UK261, Canada APPR) and the passenger-vs-airline negotiation, then issues a ruling and award.",
                        "rh_ombudsman.md")
    proto = Protocol(name="flight-ombudsman", version="1.0")

    @proto.on_message(OmbudsmanCase, replies=OmbudsmanRuling)
    async def on_case(ctx: Context, sender: str, c: OmbudsmanCase):
        from common import parse_json
        raw = await llm(OMBUDSMAN_SYSTEM, f"Flight: {c.flight}\nEvidence: {c.evidence}\nRegulations: {c.rules}\n"
                                          f"Claimed: {c.claimed}\nTranscript:\n{c.transcript}", json_mode=True, max_tokens=350)
        j = parse_json(raw) or {}
        await ctx.send(sender, OmbudsmanRuling(ruling=str(j.get("ruling", "PASSENGER")).upper(),
                                               award=str(j.get("award", c.claimed))[:200],
                                               reasoning=str(j.get("reasoning", raw))[:700]))

    agent.include(proto, publish_manifest=True)
else:
    raise SystemExit("usage: rh_agents.py witness|desk|ombudsman")

if __name__ == "__main__":
    agent.run()
