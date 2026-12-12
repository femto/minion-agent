#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Tests for the tool functions used with SmolaAgents.

This module tests the actual tool functions as standalone components,
without integration with SmolaAgents or the MinionProviderToSmolAdapter.
"""

import os
import sys
import pytest
from datetime import datetime
from typing import List, Dict, Any, Optional

# Add parent directory to path to import from minion_agent
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_date_tool():
    """Test the date_tool function."""
    def date_tool() -> str:
        """Get the current date.
        
        Returns:
            str: The current date in YYYY-MM-DD format.
        """
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d")
    
    # Check that the function returns a string in the expected format
    result = date_tool()
    assert isinstance(result, str)
    
    # Check that the result is in the format YYYY-MM-DD
    try:
        datetime.strptime(result, "%Y-%m-%d")
    except ValueError:
        pytest.fail("date_tool did not return a date in the format YYYY-MM-DD")


def test_capital_tool():
    """Test the capital_tool function."""
    def capital_tool(country: str) -> str:
        """Get the capital of a country.
        
        Args:
            country: The name of the country to look up.
            
        Returns:
            str: The capital city of the specified country.
        """
        capitals = {
            "usa": "Washington, D.C.",
            "france": "Paris",
            "japan": "Tokyo",
            "australia": "Canberra",
            "brazil": "Brasília",
            "india": "New Delhi",
        }
        return capitals.get(country.lower(), f"I don't know the capital of {country}")
    
    # Test known capitals
    assert capital_tool("USA") == "Washington, D.C."
    assert capital_tool("France") == "Paris"
    assert capital_tool("JAPAN") == "Tokyo"
    
    # Test case insensitivity
    assert capital_tool("france") == "Paris"
    assert capital_tool("FRANCE") == "Paris"
    
    # Test unknown capital
    assert capital_tool("Germany") == "I don't know the capital of Germany"


def test_calculate_tool():
    """Test the calculate tool function."""
    def calculate(expression: str) -> str:
        """Calculate the result of a mathematical expression.
        
        Args:
            expression: The mathematical expression to evaluate.
            
        Returns:
            str: The result of the calculation or an error message.
        """
        try:
            # Use eval safely with only math operations
            # This is just for demonstration purposes
            allowed_names = {"__builtins__": {}}
            result = eval(expression, allowed_names)
            return str(result)
        except Exception as e:
            return f"Error calculating: {str(e)}"
    
    # Test basic calculations
    assert calculate("2 + 2") == "4"
    assert calculate("3 * 4") == "12"
    assert calculate("10 / 2") == "5.0"
    assert calculate("2 ** 3") == "8"
    
    # Test complex calculation
    assert calculate("123 * 456 + 789") == "56877"
    
    # Test error handling
    assert calculate("1/0").startswith("Error calculating")
    assert calculate("invalid").startswith("Error calculating") 

def test_search_youcom_missing_api_key(monkeypatch):
    """Test that search_youcom returns a clear message when YDC_API_KEY is not set."""
    from minion_agent.tools.web_browsing import search_youcom

    monkeypatch.delenv("YDC_API_KEY", raising=False)
    result = search_youcom("minion agent framework")
    assert result == "YDC_API_KEY environment variable not set."


def test_search_youcom_formats_results(monkeypatch):
    """Test that search_youcom formats API results the same way as search_tavily."""
    from minion_agent.tools import web_browsing
    from minion_agent.tools.web_browsing import search_youcom

    monkeypatch.setenv("YDC_API_KEY", "test-key")

    class _FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "results": {
                    "web": [
                        {
                            "title": "Minion Agent",
                            "url": "https://example.com/minion",
                            "description": "A simple agent framework.",
                            "snippets": [],
                        },
                        {
                            "title": "Second result",
                            "url": "https://example.com/two",
                            "description": "Fallback description.",
                            "snippets": ["Another snippet."],
                        },
                    ]
                }
            }

    def _fake_post(url, headers=None, json=None, timeout=None):
        assert url == "https://ydc-index.io/v1/search"
        assert headers["X-API-Key"] == "test-key"
        assert (json or {})["query"] == "minion agent framework"
        return _FakeResponse()

    monkeypatch.setattr(web_browsing.requests, "post", _fake_post)
    result = search_youcom("minion agent framework")
    assert "[Minion Agent](https://example.com/minion)" in result
    assert "A simple agent framework." in result
    assert "[Second result](https://example.com/two)" in result
    assert "Another snippet." in result


def test_search_youcom_handles_request_error(monkeypatch):
    """Test that search_youcom returns an error message instead of raising."""
    from requests.exceptions import ConnectionError as RequestsConnectionError

    from minion_agent.tools import web_browsing
    from minion_agent.tools.web_browsing import search_youcom

    monkeypatch.setenv("YDC_API_KEY", "test-key")

    def _fake_post(url, headers=None, json=None, timeout=None):
        raise RequestsConnectionError("no network")

    monkeypatch.setattr(web_browsing.requests, "post", _fake_post)
    result = search_youcom("minion agent framework")
    assert result.startswith("Error fetching You.com search:")


def test_search_youcom_non_numeric_max_results(monkeypatch):
    """Test that a non-numeric max_results returns an error message instead of raising."""
    from minion_agent.tools import web_browsing
    from minion_agent.tools.web_browsing import search_youcom

    monkeypatch.setenv("YDC_API_KEY", "test-key")

    post_called = {"called": False}

    def _fail_post(url, headers=None, json=None, timeout=None):
        post_called["called"] = True
        return None

    monkeypatch.setattr(web_browsing.requests, "post", _fail_post)
    result = search_youcom("minion agent framework", max_results="many")
    assert result.startswith("An unexpected error occurred:")
    assert not post_called["called"], "requests.post should not be called for a bad max_results"


def _keenable_fake(monkeypatch, expected_url, expect_key):
    from minion_agent.tools import web_browsing

    class _FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "results": [
                    {"title": "Minion Agent", "url": "https://example.com/minion", "description": "A simple agent framework."},
                    {"title": "Second result", "url": "https://example.com/two", "snippet": "Snippet fallback."},
                ]
            }

    calls = {}

    def _fake_post(url, headers=None, json=None, timeout=None):
        calls["url"] = url
        assert url == expected_url
        if expect_key:
            assert headers["X-API-Key"] == "test-key"
        else:
            assert "X-API-Key" not in headers
        assert headers["X-Keenable-Title"] == "minion-agent"
        assert json == {"query": "minion agent framework", "max_results": 2}
        return _FakeResponse()

    monkeypatch.setattr(web_browsing.requests, "post", _fake_post)
    return calls


def test_search_keenable_keyed(monkeypatch):
    from minion_agent.tools.web_browsing import search_keenable

    monkeypatch.setenv("KEENABLE_API_KEY", "test-key")
    calls = _keenable_fake(monkeypatch, "https://api.keenable.ai/v1/search", True)
    result = search_keenable("minion agent framework", max_results=2)
    assert calls["url"] == "https://api.keenable.ai/v1/search"
    assert "[Minion Agent](https://example.com/minion)" in result
    assert "A simple agent framework." in result
    assert "Snippet fallback." in result


def test_search_keenable_keyless(monkeypatch):
    from minion_agent.tools.web_browsing import search_keenable

    monkeypatch.delenv("KEENABLE_API_KEY", raising=False)
    _keenable_fake(monkeypatch, "https://api.keenable.ai/v1/search/public", False)
    result = search_keenable("minion agent framework", max_results=2)
    assert "[Second result](https://example.com/two)" in result


def test_search_keenable_request_error(monkeypatch):
    from minion_agent.tools import web_browsing
    from minion_agent.tools.web_browsing import search_keenable

    def _boom(*args, **kwargs):
        raise web_browsing.RequestException("down")

    monkeypatch.setattr(web_browsing.requests, "post", _boom)
    assert search_keenable("x").startswith("Error fetching Keenable search")


@pytest.mark.parametrize("requested,expected", [(0, 1), (-3, 1), (1, 1), (50, 50), (51, 50), (500, 50)])
def test_search_keenable_clamps_max_results(monkeypatch, requested, expected):
    from minion_agent.tools import web_browsing
    from minion_agent.tools.web_browsing import search_keenable

    monkeypatch.delenv("KEENABLE_API_KEY", raising=False)
    seen = {}

    class _FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"results": []}

    def _fake_post(url, headers=None, json=None, timeout=None):
        seen["payload"] = json
        return _FakeResponse()

    monkeypatch.setattr(web_browsing.requests, "post", _fake_post)
    search_keenable("q", max_results=requested)
    assert seen["payload"] == {"query": "q", "max_results": expected}


def _capture_keenable_post(monkeypatch):
    from minion_agent.tools import web_browsing

    seen = {}

    class _FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"results": []}

    def _fake_post(url, headers=None, json=None, timeout=None):
        seen["payload"] = json
        return _FakeResponse()

    monkeypatch.setattr(web_browsing.requests, "post", _fake_post)
    return seen


def test_search_keenable_forwards_objective_trimmed_and_capped(monkeypatch):
    from minion_agent.tools.web_browsing import search_keenable

    monkeypatch.delenv("KEENABLE_API_KEY", raising=False)
    seen = _capture_keenable_post(monkeypatch)
    search_keenable("q", max_results=2, objective="  find the 2024 release date  ")
    assert seen["payload"] == {
        "query": "q",
        "max_results": 2,
        "objective": "find the 2024 release date",
    }
    search_keenable("q", objective="a" * 1500)
    assert seen["payload"]["objective"] == "a" * 1000


@pytest.mark.parametrize("objective", [None, "", "   \n\t "])
def test_search_keenable_omits_blank_objective(monkeypatch, objective):
    from minion_agent.tools.web_browsing import search_keenable

    monkeypatch.delenv("KEENABLE_API_KEY", raising=False)
    seen = _capture_keenable_post(monkeypatch)
    search_keenable("q", max_results=3, objective=objective)
    assert seen["payload"] == {"query": "q", "max_results": 3}


def test_objective_is_only_a_keenable_tool_argument():
    import inspect

    from minion_agent.tools import web_browsing

    assert "objective" in inspect.signature(web_browsing.search_keenable).parameters
    for name in ("search_web", "search_tavily", "search_youcom"):
        tool_fn = getattr(web_browsing, name)
        assert "objective" not in inspect.signature(tool_fn).parameters
        assert "objective" not in (tool_fn.__doc__ or "")
