"""Registry metadata for the 10 specialized AI Quant Agents."""

from typing import Dict, List

AGENT_DEFINITIONS: List[Dict[str, str]] = [
    {
        "agent_id": "AGENT_01",
        "agent_name": "DATA SCOUT",
        "role": "Market Data & Liquidity Validator",
    },
    {
        "agent_id": "AGENT_02",
        "agent_name": "REGIME ANALYST",
        "role": "EMA & ADX Trend Regime Classifier",
    },
    {
        "agent_id": "AGENT_03",
        "agent_name": "BREAKOUT HUNTER",
        "role": "Volume & S/R Breakout Detector",
    },
    {
        "agent_id": "AGENT_04",
        "agent_name": "STRUCTURE SPECIALIST",
        "role": "HH/HL/LH/LL & BOS/CHoCH Analyst",
    },
    {
        "agent_id": "AGENT_05",
        "agent_name": "QUANT OSCILLATOR",
        "role": "RSI, MACD & Momentum Evaluator",
    },
    {
        "agent_id": "AGENT_06",
        "agent_name": "STRATEGY ARCHITECT",
        "role": "Multi-Factor Strategy Synthesizer",
    },
    {
        "agent_id": "AGENT_07",
        "agent_name": "RISK MANAGER",
        "role": "Position Sizing & Risk Enforcer",
    },
    {
        "agent_id": "AGENT_08",
        "agent_name": "INTERNAL AUDITOR",
        "role": "Entry Validity & R:R Verifier",
    },
    {
        "agent_id": "AGENT_09",
        "agent_name": "INVESTMENT COMMITTEE",
        "role": "Final Consensus & Approval Authority",
    },
    {
        "agent_id": "AGENT_10",
        "agent_name": "DESK REPORTER",
        "role": "Decision Logging & Executive Briefing",
    },
]
