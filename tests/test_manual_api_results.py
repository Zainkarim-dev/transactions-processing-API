import json

from scripts.run_api_tests import redact_sensitive_fields


def test_manual_api_results_redact_tokens_and_test_emails():
    sensitive_token = "test-token-value"
    sensitive_email = "tester@example.test"
    result = redact_sensitive_fields(
        {
            "access_token": sensitive_token,
            "user": {"email": sensitive_email},
            "accounts": [{"currency": "USD"}],
        }
    )
    serialized = json.dumps(result)

    assert sensitive_token not in serialized
    assert sensitive_email not in serialized
    assert result["accounts"] == [{"currency": "USD"}]
