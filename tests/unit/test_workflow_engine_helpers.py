"""Unit tests for the pure-logic pieces of the workflow engine — the
topological sort, condition evaluation, and branch-blocking logic that
decides which nodes run and which get skipped. No DB required: edges are
faked with SimpleNamespace since the engine only reads a few attributes
off them."""
from types import SimpleNamespace

import pytest

from app.services.workflow_engine import _edge_blocked, _topo_order, evaluate_condition


def edge(source, target, label=None, condition=None):
    return SimpleNamespace(source_node_key=source, target_node_key=target, label=label, condition=condition)


class TestEvaluateCondition:
    def test_eq_true(self):
        assert evaluate_condition({"field": "input.payload.status", "op": "eq", "value": "open"}, {"input": {"payload": {"status": "open"}}})

    def test_eq_false(self):
        assert not evaluate_condition({"field": "input.payload.status", "op": "eq", "value": "closed"}, {"input": {"payload": {"status": "open"}}})

    def test_neq(self):
        ctx = {"input": {"payload": {"status": "open"}}}
        assert evaluate_condition({"field": "input.payload.status", "op": "neq", "value": "closed"}, ctx)

    def test_contains(self):
        ctx = {"input": {"payload": {"tags": ["urgent", "billing"]}}}
        assert evaluate_condition({"field": "input.payload.tags", "op": "contains", "value": "urgent"}, ctx)

    def test_gt_numeric(self):
        ctx = {"input": {"payload": {"amount": 750}}}
        assert evaluate_condition({"field": "input.payload.amount", "op": "gt", "value": 500}, ctx)

    def test_gt_false_below_threshold(self):
        ctx = {"input": {"payload": {"amount": 100}}}
        assert not evaluate_condition({"field": "input.payload.amount", "op": "gt", "value": 500}, ctx)

    @pytest.mark.parametrize("op,a,b,expected", [
        ("gte", 500, 500, True), ("lt", 100, 500, True), ("lte", 500, 500, True), ("lt", 500, 100, False),
    ])
    def test_numeric_ops(self, op, a, b, expected):
        ctx = {"input": {"payload": {"amount": a}}}
        assert evaluate_condition({"field": "input.payload.amount", "op": op, "value": b}, ctx) is expected

    def test_non_numeric_comparison_is_false_not_error(self):
        ctx = {"input": {"payload": {"amount": "not-a-number"}}}
        assert not evaluate_condition({"field": "input.payload.amount", "op": "gt", "value": 5}, ctx)

    def test_unknown_op_returns_false(self):
        ctx = {"input": {"payload": {"amount": 5}}}
        assert not evaluate_condition({"field": "input.payload.amount", "op": "bogus", "value": 5}, ctx)

    def test_missing_field_resolves_none(self):
        ctx = {"input": {"payload": {}}}
        assert not evaluate_condition({"field": "input.payload.missing", "op": "eq", "value": "x"}, ctx)


class TestTopoOrder:
    def test_linear_chain(self):
        edges = [edge("a", "b"), edge("b", "c")]
        order = _topo_order(["a", "b", "c"], edges)
        assert order.index("a") < order.index("b") < order.index("c")

    def test_diamond_dependency(self):
        # a -> b, a -> c, b -> d, c -> d
        edges = [edge("a", "b"), edge("a", "c"), edge("b", "d"), edge("c", "d")]
        order = _topo_order(["a", "b", "c", "d"], edges)
        assert order.index("a") < order.index("b")
        assert order.index("a") < order.index("c")
        assert order.index("b") < order.index("d")
        assert order.index("c") < order.index("d")

    def test_disconnected_nodes_still_included(self):
        edges = [edge("a", "b")]
        order = _topo_order(["a", "b", "orphan"], edges)
        assert set(order) == {"a", "b", "orphan"}

    def test_cycle_does_not_crash_and_includes_all_nodes(self):
        edges = [edge("a", "b"), edge("b", "a")]
        order = _topo_order(["a", "b"], edges)
        assert set(order) == {"a", "b"}


class TestEdgeBlocked:
    def test_not_blocked_when_no_branch_marker(self):
        e = edge("cond", "target")
        assert not _edge_blocked(e, context={}, skip_targets=set())

    def test_blocked_when_source_is_skipped(self):
        e = edge("cond", "target")
        assert _edge_blocked(e, context={}, skip_targets={"cond"})

    def test_blocked_when_branch_mismatches_true_edge(self):
        e = edge("cond", "target", label="true")
        context = {"branch:cond": "false"}
        assert _edge_blocked(e, context, skip_targets=set())

    def test_not_blocked_when_branch_matches(self):
        e = edge("cond", "target", label="true")
        context = {"branch:cond": "true"}
        assert not _edge_blocked(e, context, skip_targets=set())

    def test_condition_dict_branch_takes_precedence_over_label(self):
        e = edge("cond", "target", label="true", condition={"branch": "false"})
        context = {"branch:cond": "false"}
        assert not _edge_blocked(e, context, skip_targets=set())
