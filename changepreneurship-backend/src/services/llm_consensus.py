import os
import logging
from typing import List, Dict, Any

from .llm_client import LLMClient


logger = logging.getLogger(__name__)


class LLMConsensus:
    """
    Orchestrates multi-model consensus with peer review.

    Algorithm (simplified):
    1) Run N models/providers on the same prompt -> initial findings.
    2) Identify minority findings (unique claims vs majority).
    3) Peer-review: Ask non-claiming models to re-check specifically the minority claim.
    4) If re-check confirms, mark as Niche Insight; if rejected, mark as Hallucination.
    5) Return structured result with confidence scores.
    """

    def __init__(self, configs: List[Dict[str, Any]]):
        # configs: [{provider, model, weight(optional)}]
        # Each client is constructed with an explicit provider/model, which pins
        # it to that single provider (bypassing LLM_PROVIDER_CHAIN) — this used to
        # mutate process-wide os.environ per config, which (a) did nothing once
        # LLM_PROVIDER_CHAIN was set — every client silently ran the same fallback
        # chain instead of the requested distinct provider — and (b) leaked the
        # last config's values into every other request on the same worker.
        self.clients: List[Dict[str, Any]] = []
        for cfg in configs:
            provider = cfg.get("provider", os.getenv("LLM_PROVIDER", "groq"))
            model = cfg.get("model", os.getenv("LLM_MODEL", "llama-3.3-70b-versatile"))
            client = LLMClient(provider=provider, model=model)
            self.clients.append({
                "client": client,
                "weight": float(cfg.get("weight", 1.0)),
                "provider": client.provider,
                "model": client.model,
            })

    def run(self, prompt: str, system: str = "") -> Dict[str, Any]:
        initial: List[Dict[str, Any]] = []
        for c in self.clients:
            try:
                text = c["client"].generate(prompt=prompt, system=system)
            except Exception as exc:
                logger.warning(
                    "Consensus provider failed provider=%s error_type=%s",
                    c["provider"],
                    type(exc).__name__,
                )
                continue
            if not isinstance(text, str) or not text.strip():
                continue
            initial.append({
                "provider": c["provider"],
                "model": c["model"],
                "text": text.strip(),
                "_client": c,
            })

        # Simple extraction: split into bullet-like lines
        findings_by_model: List[List[str]] = []
        for r in initial:
            lines = [ln.strip("- • ").strip() for ln in r["text"].splitlines() if ln.strip()]
            findings_by_model.append(lines)

        # Tally findings frequency
        freq: Dict[str, int] = {}
        for lines in findings_by_model:
            for f in set(lines):
                freq[f] = freq.get(f, 0) + 1

        majority_threshold = max(2, len(initial) // 2 + 1)
        majority = {f for f, n in freq.items() if n >= majority_threshold}
        minority = {f for f, n in freq.items() if n < majority_threshold}

        peer_reviews: List[Dict[str, Any]] = []
        for claim in minority:
            # Ask all models that did not report the claim to re-check explicitly
            recheck_prompt = (
                f"Minority claim detected: '{claim}'. Re-check specifically for evidence supporting or refuting this claim.\n"
                "Return one of: CONFIRM niche insight with reasoning, or REJECT as hallucination with reasoning."
            )
            confirmations = 0
            rejections = 0
            details: List[Dict[str, Any]] = []
            for idx, response in enumerate(initial):
                model_findings = set(findings_by_model[idx])
                if claim in model_findings:
                    continue
                c = response["_client"]
                try:
                    txt = c["client"].generate(
                        prompt=recheck_prompt,
                        system="Peer review for claim validation",
                    )
                except Exception:
                    continue
                if not isinstance(txt, str) or not txt.strip():
                    continue
                txt = txt.strip()
                verdict = "UNDETERMINED"
                content_low = txt.lower()
                if "confirm" in content_low and "hallucination" not in content_low:
                    verdict = "CONFIRM"
                    confirmations += 1
                elif "reject" in content_low or "hallucination" in content_low:
                    verdict = "REJECT"
                    rejections += 1
                details.append({"provider": c["provider"], "model": c["model"], "verdict": verdict, "text": txt})

            label = (
                "niche_insight"
                if confirmations > 0 and confirmations >= rejections
                else "hallucination"
            )
            peer_reviews.append({"claim": claim, "label": label, "confirmations": confirmations, "rejections": rejections, "details": details})

        result = {
            "majority": sorted(list(majority)),
            "minority_reviews": peer_reviews,
            "raw": [
                {
                    "provider": response["provider"],
                    "model": response["model"],
                    "text": response["text"],
                }
                for response in initial
            ],
        }
        return result
