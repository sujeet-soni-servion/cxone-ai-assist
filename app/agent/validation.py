"""Deterministic checks on a draft before a human sees it. No model involved."""
import re


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def validate(message: str, requirements: dict, recommendations: list, references: list) -> dict:
    findings = []

    def add(severity: str, capability: str | None, text: str):
        findings.append({"severity": severity, "capability": capability, "message": text})

    texts = {r["ref_id"]: r["snippet"] for r in references}
    covered = {r["capability"] for r in recommendations}
    for cap in requirements["capabilities"]:
        if cap not in covered:
            add("blocking", cap, "Requirement has no recommendation.")
    for r in recommendations:
        if any(c not in texts for c in r["citations"]):
            add("blocking", r["capability"], "Cites a reference that was not retrieved.")
        if not r["citations"]:
            add("warning", r["capability"], "No supporting documentation: design manually.")
        # A figure that appears in neither the sources nor the requirement is unsupported.
        source = " ".join([message, str(requirements), *r["steps"], *(texts.get(c, "") for c in r["citations"])])
        invented = _numbers(r["summary"]) - _numbers(source) if r["citations"] else set()
        if invented:
            add("blocking", r["capability"], f"Summary states unsupported figures: {', '.join(sorted(invented))}.")
    if requirements.get("compliance") and "compliance" not in covered:
        add("warning", "compliance", "Compliance rules were named but not addressed.")
    return {"passed": not any(f["severity"] == "blocking" for f in findings), "findings": findings}
