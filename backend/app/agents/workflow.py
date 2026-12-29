"""Orchestrator: a fixed two-wave parallel workflow, so it cannot loop."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.agents import schemas as S
from app.config import Settings
from app.models import AgentLog, AgentRun, DocumentChunk, Paper
from app.services.llm import LLM
from app.services.retrieval import Embed, search, search_many

FIELDS = [
    "dataset name", "dataset source or version", "preprocessing", "model architecture",
    "hyperparameters", "learning rate", "batch size", "optimizer",
    "training configuration", "hardware", "evaluation metrics", "experimental setup",
    "random seeds",
]


def passages(chunks: list[DocumentChunk]) -> str:
    return "\n\n".join(f"[chunk_id={c.id}] {c.text}" for c in chunks)


def cite(chunk_id: int | None, quote: str, shown: list[DocumentChunk]) -> dict | None:
    """Accept a citation only if the quote really is in a passage the model saw."""
    wanted = " ".join(quote.split())
    for chunk in shown:
        if (
            chunk.id == chunk_id
            and len(wanted) >= 15
            and wanted in " ".join(chunk.text.split())
        ):
            return {"chunk_id": chunk.id, "page": chunk.page_number, "quote": wanted}
    return None


class Workflow:
    def __init__(
        self,
        paper: Paper,
        llm: LLM,
        embed: Embed,
        settings: Settings,
        fast_llm: LLM | None = None,
    ) -> None:
        self.paper = paper
        self.llm = llm
        self.fast_llm = fast_llm or llm
        self.embed = embed
        self.settings = settings
        # Materialize chunks on the main thread before any worker threads run.
        chunks = list(paper.chunks)
        limit = max(1, settings.max_context_words // settings.chunk_words)
        self.context = chunks[:limit]
        self.result: dict = {
            "coverage": {"chunks_read": len(self.context), "chunks_total": len(chunks)}
        }

    def find(self, query: str, k: int) -> list[tuple[DocumentChunk, float]]:
        return search(self.paper, query, self.embed, self.settings, k)

    def _run_analyst(self) -> dict:
        out = self.fast_llm.ask(
            "Analyse the paper. List at most 8 checkable claims.",
            passages(self.context), S.Analysis,
        )
        return out.model_dump()

    def analyst(self) -> None:
        self.result["analysis"] = self._run_analyst()

    def _run_methodology(self) -> dict:
        out = self.fast_llm.ask(
            "Extract the methodology and note what is missing.",
            passages(self.context), S.Methodology,
        )
        return out.model_dump()

    def methodology(self) -> None:
        self.result["methodology"] = self._run_methodology()

    def _verify_one(self, claim: str, hits: list[tuple[DocumentChunk, float]]) -> dict:
        shown = [c for c, _ in hits]
        out = self.fast_llm.ask(
            "Judge the claim. 'contradicted' needs a passage that conflicts with it; "
            "absence of support is 'insufficient_evidence'.",
            f"Claim: {claim}\n\n{passages(shown)}", S.Verdict,
        )
        evidence = cite(out.chunk_id, out.quote, shown)
        status = out.status
        if status != "insufficient_evidence" and evidence is None:
            status = "unverified"
        if evidence:
            evidence["relevance"] = round({c.id: s for c, s in hits}[out.chunk_id], 3)
        return {"claim": claim, "status": status, "evidence": evidence}

    def verification(self) -> None:
        claims_to_check = self.result["analysis"]["claims"][:8]
        if not claims_to_check:
            self.result["claims"] = []
            return
        all_hits = search_many(self.paper, claims_to_check, self.embed, self.settings, 4)
        results: list[dict | None] = [None] * len(claims_to_check)
        with ThreadPoolExecutor(max_workers=min(4, len(claims_to_check))) as pool:
            futures = {
                pool.submit(self._verify_one, claim, hits): idx
                for idx, (claim, hits) in enumerate(zip(claims_to_check, all_hits))
            }
            for future in as_completed(futures):
                results[futures[future]] = future.result()
        self.result["claims"] = [r for r in results if r is not None]

    def _run_reproducibility(self) -> dict:
        all_hits = search_many(self.paper, FIELDS, self.embed, self.settings, 2)
        found = {c.id: c for hits in all_hits for c, _ in hits}
        shown = list(found.values())
        out = self.fast_llm.ask(
            f"For each field say whether the paper specifies it: {', '.join(FIELDS)}.",
            passages(shown), S.Reproducibility,
        )
        answers = {i.field.lower(): i for i in out.items}
        items = []
        for field in FIELDS:
            item = answers.get(field)
            status = item.status if item else "manual_check"
            evidence = cite(item.chunk_id, item.quote, shown) if item else None
            if status in ("found", "partial") and evidence is None:
                status = "manual_check"
            items.append({"field": field, "status": status, "evidence": evidence})
        applicable = [i for i in items if i["status"] != "not_applicable"]
        points = sum({"found": 1, "partial": 0.5}.get(i["status"], 0) for i in applicable)
        return {
            "items": items,
            "score": round(100 * points / len(applicable)) if applicable else None,
        }

    def reproducibility(self) -> None:
        self.result["reproducibility"] = self._run_reproducibility()

    def _run_reviewer(self) -> dict:
        # Uses primary (local) LLM so heavy full-text critique runs alongside cloud Wave 1 tasks.
        out = self.llm.ask(
            "Critique the method, evaluation, baselines and alternative explanations. "
            "'documented' means the paper itself states it; otherwise 'hypothesis'.",
            passages(self.context), S.Review,
        )
        observations = []
        for o in out.observations:
            evidence = cite(o.chunk_id, o.quote, self.context)
            kind = o.kind if evidence else "hypothesis"
            observations.append({"text": o.text, "kind": kind, "evidence": evidence})
        return {"observations": observations, "future_directions": out.future_directions}

    def reviewer(self) -> None:
        self.result["review"] = self._run_reviewer()


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def run(
    engine: Engine,
    run_id: int,
    llm: LLM,
    embed: Embed,
    settings: Settings,
    fast_llm: LLM | None = None,
) -> None:
    with Session(engine, expire_on_commit=False) as db:
        record = db.get(AgentRun, run_id)
        if record is None:
            return
        paper = db.get(Paper, record.paper_id)
        if paper is None:
            record.status = "failed"
            db.commit()
            return
        flow = Workflow(paper, llm, embed, settings, fast_llm)
        record.status = "running"

        # Wave 1: run independent steps concurrently (cloud + local hybrid).
        wave1 = [
            ("analyst", "analysis", flow._run_analyst),
            ("methodology", "methodology", flow._run_methodology),
            ("reproducibility", "reproducibility", flow._run_reproducibility),
            ("reviewer", "review", flow._run_reviewer),
        ]
        logs_by_name: dict[str, AgentLog] = {}
        for name, _, _ in wave1:
            log = AgentLog(agent=name, status="running", started_at=_now())
            record.logs.append(log)
            logs_by_name[name] = log
        db.commit()

        failed = False
        with ThreadPoolExecutor(max_workers=len(wave1)) as pool:
            futures = {
                pool.submit(fn): (name, result_key)
                for name, result_key, fn in wave1
            }
            for future in as_completed(futures):
                name, result_key = futures[future]
                log = logs_by_name[name]
                try:
                    flow.result[result_key] = future.result()
                    log.status = "completed"
                except Exception as exc:  # noqa: BLE001 - record any agent failure
                    log.status, log.error, failed = "failed", str(exc), True
                log.finished_at = _now()
                record.result = dict(flow.result)
                db.commit()

        if failed or "analysis" not in flow.result:
            record.status = "failed"
            db.commit()
            return

        # Wave 2: verify extracted claims in parallel using fast_llm.
        v_log = AgentLog(agent="verification", status="running", started_at=_now())
        record.logs.append(v_log)
        db.commit()
        try:
            flow.verification()
            v_log.status = "completed"
        except Exception as exc:  # noqa: BLE001 - record any agent failure
            v_log.status, v_log.error, failed = "failed", str(exc), True
        v_log.finished_at = _now()
        record.result = dict(flow.result)
        record.status = "failed" if failed else "completed"
        db.commit()
