from tool_fallback import extract_tool_call_from_text


def test_extracts_valid_tool():
    payload = '{"tool":"sandbox.exec","arguments":{"code":"echo"}}'
    tool = extract_tool_call_from_text(payload)
    assert tool is not None
    assert tool['function']['name'] == 'sandbox.exec'


def test_returns_none_for_invalid_json():
    assert extract_tool_call_from_text('hello') is None
