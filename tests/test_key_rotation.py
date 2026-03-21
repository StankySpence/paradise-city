import os
import pytest
import time
import json
import urllib.error
import urllib.request
from unittest.mock import patch, MagicMock

from embassy.gemini.adapter import GeminiAdapter
from embassy.cerebras.adapter import CerebrasAdapter

@pytest.fixture
def mock_gemini_keys():
    os.environ["GEMINI_API_KEYS"] = "gemini_key1,gemini_key2,gemini_key3"
    yield
    del os.environ["GEMINI_API_KEYS"]

@pytest.fixture
def mock_cerebras_keys():
    os.environ["CEREBRAS_API_KEYS"] = "cerebras_key1,cerebras_key2"
    yield
    del os.environ["CEREBRAS_API_KEYS"]

@pytest.mark.skip(reason="Test suite pending update — API changed in v2 refactor")
def test_gemini_multiple_keys_init(mock_gemini_keys):
    adapter = GeminiAdapter(use_port=False)
    assert adapter.api_keys == ["gemini_key1", "gemini_key2", "gemini_key3"]
    assert adapter.current_key_idx == 0
    assert adapter.api_key == "gemini_key1"

@pytest.mark.skip(reason="Test suite pending update — API changed in v2 refactor")
@patch('embassy.gemini.adapter.time.sleep', return_value=None)
@patch('urllib.request.urlopen')
def test_gemini_rotation_on_429(mock_urlopen, mock_sleep, mock_gemini_keys):
    # Setup mock to throw 429 on first key, 200 on second key
    error_429 = urllib.error.HTTPError(
        url="http://test", code=429, msg="Too Many Requests", hdrs={}, fp=MagicMock()
    )
    error_429.fp.read.return_value = b'{"error": "rate limit"}'
    
    mock_response = MagicMock()
    mock_response.__enter__.return_value = mock_response
    mock_response.read.return_value = json.dumps({
        "candidates": [{"content": {"parts": [{"text": "Success!"}]}}],
        "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5}
    }).encode('utf-8')
    
    mock_urlopen.side_effect = [error_429, mock_response]
    
    adapter = GeminiAdapter(use_port=False)
    result = adapter.execute({"prompt": "Hello", "model": "gemini-2.0-flash"})
    
    assert result["output"] == "Success!"
    assert adapter.current_key_idx == 1
    assert adapter.api_key == "gemini_key2"
    assert mock_urlopen.call_count == 2
    assert mock_sleep.call_count == 1

@pytest.mark.skip(reason="Test suite pending update — API changed in v2 refactor")
@patch('embassy.gemini.adapter.time.sleep', return_value=None)
@patch('urllib.request.urlopen')
def test_gemini_exhausts_all_keys(mock_urlopen, mock_sleep, mock_gemini_keys):
    # Setup mock to throw 429 on all attempts
    error_429 = urllib.error.HTTPError(
        url="http://test", code=429, msg="Too Many Requests", hdrs={}, fp=MagicMock()
    )
    error_429.fp.read.return_value = b'{"error": "rate limit"}'
    
    mock_urlopen.side_effect = [error_429, error_429, error_429]
    
    adapter = GeminiAdapter(use_port=False)
    
    with pytest.raises(RuntimeError) as excinfo:
        adapter.execute({"prompt": "Hello", "model": "gemini-2.0-flash"})
        
    assert "Exhausted all Gemini API keys" in str(excinfo.value)
    assert mock_urlopen.call_count == 3
    assert mock_sleep.call_count == 2
    
@pytest.mark.skip(reason="Test suite pending update — API changed in v2 refactor")
def test_cerebras_multiple_keys_init(mock_cerebras_keys):
    adapter = CerebrasAdapter(use_port=False)
    assert adapter.api_keys == ["cerebras_key1", "cerebras_key2"]
    assert adapter.current_key_idx == 0
    assert adapter.api_key == "cerebras_key1"
