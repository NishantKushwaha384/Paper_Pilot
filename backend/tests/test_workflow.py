import numpy as np
from test_papers import env, make_pdf, upload  # noqa: F401

from app.agents import schemas as S
from app.core.database import Session
from app.main import app
from app.models import AgentRun
from app.services.llm import LLMError, _strip_json_fences, get_fast_llm, get_llm
from app.services.retrieval import get_embedder

TEXT = "Our model reaches 91 percent accuracy on the test set."


class FakeLLM:
    def __init__(self, quote: str, fail: bool = False) -> None:
        self.quote, self.fail = quote, fail

    def ask(self, task, content, schema):
        if self.fail:
            raise LLMError("offline")
        if schema is S.Verdict:
            chunk_id = int(content.split("chunk_id=")[1].split("]")[0])
            return S.Verdict(status="supported", chunk_id=chunk_id, quote=self.quote)
        data = {
            S.Analysis: {"summary": "s", "research_problem": "p", "objectives": [],
                             "contributions": [], "claims": ["91% accuracy"]},
            S.Methodology: {"approach": "a", "models": [], "datasets": [], "metrics": [],
                                "procedure": "p", "missing_information": []},
            S.Reproducibility: {"items": []},
            S.Review: {"observations": [], "future_directions": []},
        }
        return schema(**data[schema])


def analyse(client, llm):
    app.dependency_overrides[get_llm] = lambda: llm
    app.dependency_overrides[get_embedder] = lambda: lambda t: np.ones((len(t), 4)) / 2
    paper = upload(client, make_pdf(TEXT)).json()["id"]
    run = client.post(f"/api/analysis/{paper}/start").json()["run_id"]
    return run, client.get(f"/api/analysis/{run}/status").json()


def test_real_quote_is_cited_with_page(env):  # noqa: F811
    client = env[0]
    run, state = analyse(client, FakeLLM(TEXT))
    assert state["status"] == "completed" and len(state["logs"]) == 5
    assert "p. 1" in client.get(f"/api/reports/{run}").text


def test_invented_quote_is_rejected(env):  # noqa: F811
    client = env[0]
    run, _ = analyse(client, FakeLLM("A sentence the paper never said."))
    claim = client.get(f"/api/analysis/{run}/result").json()["claims"][0]
    assert claim["status"] == "unverified" and claim["evidence"] is None


def test_failure_is_recorded(env):  # noqa: F811
    client = env[0]
    run, state = analyse(client, FakeLLM("", fail=True))
    assert state["status"] == "failed" and state["logs"][0]["error"] == "offline"
    assert client.get(f"/api/reports/{run}").status_code == 409


def test_strip_json_fences():
    assert _strip_json_fences('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert _strip_json_fences('{"a": 1}') == '{"a": 1}'


def test_duplicate_active_run_is_rejected(env):  # noqa: F811
    client, engine, _ = env
    paper = upload(client, make_pdf(TEXT)).json()["id"]
    with Session(engine) as db:
        db.add(AgentRun(paper_id=paper, status="running"))
        db.commit()
    resp = client.post(f"/api/analysis/{paper}/start")
    assert resp.status_code == 409


def test_hybrid_routing_uses_local_for_review_and_fast_for_rest(env):  # noqa: F811
    client = env[0]
    local_schemas: list[type] = []
    fast_schemas: list[type] = []

    class TrackingLLM(FakeLLM):
        def __init__(self, seen: list[type]) -> None:
            super().__init__(TEXT)
            self.seen = seen

        def ask(self, task, content, schema):
            self.seen.append(schema)
            return super().ask(task, content, schema)

    app.dependency_overrides[get_llm] = lambda: TrackingLLM(local_schemas)
    app.dependency_overrides[get_fast_llm] = lambda: TrackingLLM(fast_schemas)
    app.dependency_overrides[get_embedder] = lambda: lambda t: np.ones((len(t), 4)) / 2
    paper = upload(client, make_pdf(TEXT)).json()["id"]
    run_id = client.post(f"/api/analysis/{paper}/start").json()["run_id"]
    state = client.get(f"/api/analysis/{run_id}/status").json()
    assert state["status"] == "completed"
    assert local_schemas == [S.Review]
    assert set(fast_schemas) == {S.Analysis, S.Methodology, S.Reproducibility, S.Verdict}
