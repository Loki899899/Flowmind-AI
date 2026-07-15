"""Unit tests for the {{dotted.path}} template renderer used to wire
workflow node configs to upstream node outputs."""
from app.services.templating import render, resolve_path


class TestResolvePath:
    def test_simple_path(self):
        assert resolve_path("a.b.c", {"a": {"b": {"c": 42}}}) == 42

    def test_missing_path_returns_none(self):
        assert resolve_path("a.b.missing", {"a": {"b": {}}}) is None

    def test_non_dict_intermediate_returns_none(self):
        assert resolve_path("a.b.c", {"a": {"b": "not a dict"}}) is None


class TestRender:
    def test_full_match_replaces_with_native_type(self):
        # A value that's ONLY a template token resolves to the underlying
        # type (e.g. a dict), not a stringified version of it.
        context = {"trigger_1": {"amount": 750}}
        assert render("{{trigger_1}}", context) == {"amount": 750}

    def test_partial_match_stringifies(self):
        context = {"input": {"text": "hello"}}
        assert render("Re: {{input.text}}", context) == "Re: hello"

    def test_unresolvable_token_left_as_is(self):
        assert render("{{nonexistent.path}}", {}) == "{{nonexistent.path}}"

    def test_recurses_into_dict(self):
        context = {"input": {"payload": {"email": "a@b.com"}}}
        result = render({"to": "{{input.payload.email}}", "subject": "static"}, context)
        assert result == {"to": "a@b.com", "subject": "static"}

    def test_recurses_into_list(self):
        context = {"x": "resolved"}
        assert render(["{{x}}", "static"], context) == ["resolved", "static"]

    def test_non_string_values_pass_through(self):
        assert render(42, {}) == 42
        assert render(True, {}) is True
        assert render(None, {}) is None
