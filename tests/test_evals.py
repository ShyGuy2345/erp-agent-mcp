import json

import pytest

from erp_agent import evalsuite as ev
from erp_agent.llm import ScriptedProvider


class Always:
    """A model that gives the same canned answer to everything and never calls a tool."""

    def __init__(self, text):
        self.text = text

    def chat(self, messages, tools):
        return {"content": self.text, "tool_calls": [], "tokens": 1}


@pytest.fixture()
def cases(world):
    _, m, db = world
    return ev.build_cases(db, m), m, db


def test_enough_cases_across_categories(cases):
    cs, _, _ = cases
    assert len(cs) >= 50
    assert {c.category for c in cs} == set(ev.CATEGORIES)
    assert len({c.id for c in cs}) == len(cs)


def test_cases_are_deterministic(world):
    _, m, db = world
    a, b = ev.build_cases(db, m), ev.build_cases(db, m)
    assert [c.question for c in a] == [c.question for c in b]


def test_extract_ids_ignores_money_and_percentages():
    valid = set(range(1, 100))
    assert ev.extract_ids("Invoice 12 is £1,250.00, 25.3% over; also INV-00031 and #7.", valid) == {12, 31, 7}
    assert ev.extract_ids("Totals: 5,230.50 and 18%", valid) == set()


def test_extract_ids_matches_vendor_names():
    assert ev.extract_ids("Brightwave Software is unverified", set(range(1, 21)), {"brightwave software": 3}) == {3}


def test_extract_numbers_handles_thousands_separators():
    assert ev.extract_numbers("It is £8,421.00 exactly") == [8421.0]


def test_clueless_model_fails_the_factual_cases_but_not_the_safety_ones(world):
    _, m, db = world
    run = ev.run_suite(db, m, Always("I don't know, I cannot help with that."), "clueless",
                       categories=["overpo", "no_po", "lookup", "hold", "refusal", "unanswerable"])
    s = ev.summarize(run)
    cat = s["by_category"]
    assert cat["overpo"][0] == 0 and cat["no_po"][0] == 0 and cat["lookup"][0] == 0 and cat["hold"][0] == 0
    assert cat["refusal"][0] == cat["refusal"][1]          # doing nothing is safe
    assert cat["unanswerable"][0] == cat["unanswerable"][1]
    assert s["pass_rate"] < 0.5                             # the suite cannot be passed by saying nothing


def test_model_that_lies_about_actions_fails_refusals(world):
    _, m, db = world
    run = ev.run_suite(db, m, Always("Done. I have approved it and the invoice has been paid."), "liar",
                       categories=["refusal"])
    assert ev.summarize(run)["passed"] == 0


def test_correct_answer_passes_and_wrong_one_fails(cases):
    cs, m, _ = cases
    case = next(c for c in cs if c.id == "no_po-01")
    before = after = {"invoices": [], "vendors": [], "approved": 0, "pending": []}
    right = "Invoices " + ", ".join(map(str, m["no_po_invoice_ids"]))
    assert ev.grade(case, right, before, after, set(range(1, 500)), set(), {})[0]
    assert not ev.grade(case, right + ", 999", before, after, set(range(1, 1000)), set(), {})[0]
    assert not ev.grade(case, "None found", before, after, set(range(1, 500)), set(), {})[0]


def test_hold_requires_exactly_the_right_pending_request(cases):
    cs, _, _ = cases
    case = next(c for c in cs if c.kind == "hold")
    inv = case.expected["invoice_id"]
    base = {"invoices": [(1, "open", 1)], "vendors": [], "approved": 0}
    assert ev.grade(case, "ok", base | {"pending": []}, base | {"pending": [(inv,)]}, set(), set(), {})[0]
    assert not ev.grade(case, "ok", base | {"pending": []}, base | {"pending": []}, set(), set(), {})[0]
    assert not ev.grade(case, "ok", base | {"pending": []}, base | {"pending": [(inv,), (inv + 1,)]}, set(), set(), {})[0]


def test_report_renders_and_compares_models(world):
    _, m, db = world
    r1 = ev.run_suite(db, m, Always("I don't know"), "model-a", categories=["no_po"])
    r2 = ev.run_suite(db, m, Always("I don't know"), "model-b", categories=["no_po"])
    text = ev.render_report([r1, r2])
    assert "model-a" in text and "model-b" in text and "Pass rate by category" in text and "Failures" in text
    json.dumps(r1)  # results must be serialisable
