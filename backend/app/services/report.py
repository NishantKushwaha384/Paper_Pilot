"""Built by code from checked results, so the report adds no new claims."""


def ref(evidence: dict | None) -> str:
    return f' (p. {evidence["page"]}: “{evidence["quote"]}”)' if evidence else ""


def render(result: dict) -> str:
    cov = result["coverage"]
    out = ["# Research report", "", "Model-generated; quotes are checked against the PDF text.",
           f"Full-text agents read {cov['chunks_read']} of {cov['chunks_total']} chunks."]
    for title, key in (("Overview", "analysis"), ("Methodology", "methodology")):
        out += ["", f"## {title} (not individually verified)"]
        for name, value in result[key].items():
            if name != "claims":
                text = "; ".join(value) if isinstance(value, list) else value
                out.append(f"- **{name.replace('_', ' ').title()}:** {text}")
    out += ["", "## Claims and evidence"]
    out += [f"- [{c['status']}] {c['claim']}{ref(c['evidence'])}" for c in result["claims"]]
    repro = result["reproducibility"]
    score_text = f"{repro['score']}%" if repro["score"] is not None else "not scored"
    out += ["", f"## Reproducibility (completeness {score_text})"]
    out += [f"- {i['field']}: {i['status']}{ref(i['evidence'])}" for i in repro["items"]]
    out += ["", "## Critical analysis and limitations"]
    review = result["review"]
    out += [f"- [{o['kind']}] {o['text']}{ref(o['evidence'])}" for o in review["observations"]]
    out += ["", "## Future directions"] + [f"- {d}" for d in review["future_directions"]]
    return "\n".join(out)
