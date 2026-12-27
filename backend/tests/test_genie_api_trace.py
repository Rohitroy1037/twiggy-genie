import pytest

from app.routes.genie import parse_tool_calls


def test_parse_tool_calls_extracts_only_assistant_function_calls():
    messages = [
        {
            "role": "assistant",
            "tool_calls": [
                {
                    "id": "call-1",
                    "type": "function",
                    "function": {
                        "name": "search_restaurants",
                        "arguments": "{\"city\":\"Delhi\",\"is_open\":true}"
                    }
                },
                {
                    "id": "call-2",
                    "type": "function",
                    "function": {
                        "name": "get_menu",
                        "arguments": "{\"restaurant_id\":\"R001\"}"
                    }
                }
            ]
        },
        {
            "role": "tool",
            "name": "get_menu",
            "content": "{\"dishes\":[]}"
        },
        {
            "role": "assistant",
            "content": "Here are the verified options."
        }
    ]

    calls = parse_tool_calls(messages)

    assert [call["name"] for call in calls] == [
        "search_restaurants",
        "get_menu"
    ]
    assert calls[0]["arguments"] == "{\"city\":\"Delhi\",\"is_open\":true}"


def test_parse_tool_calls_handles_missing_or_invalid_function_payloads():
    messages = [
        {"role": "assistant", "tool_calls": [{"function": None}]},
        {"role": "tool", "name": "search_restaurants", "content": "{}"},
        {"role": "assistant", "content": "No tools used."}
    ]

    assert parse_tool_calls(messages) == []
