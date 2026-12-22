from utils.redaction import redact_secrets, redact_dict, redact_evidence


class TestRedactSecrets:
    def test_redacts_github_classic_token(self):
        assert "ghp_[REDACTED]" in redact_secrets("token=ghp_abcdefghijklmnopqrstuvwxyz1234567890")

    def test_redacts_github_fine_grained_token(self):
        assert "github_pat_[REDACTED]" in redact_secrets("github_pat_abc123def456.xyz789")

    def test_redacts_api_key(self):
        result = redact_secrets('api_key=sk-1234567890abcdef1234567890abcdef')
        assert "[REDACTED]" in result
        assert "sk-1234567890abcdef1234567890abcdef" not in result

    def test_redacts_password(self):
        result = redact_secrets('password=supersecret1234567890')
        assert "[REDACTED]" in result
        assert "supersecret1234567890" not in result

    def test_redacts_private_key_pem(self):
        pem = "-----BEGIN RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEA...\n-----END RSA PRIVATE KEY-----"
        result = redact_secrets(pem)
        assert "MIIEpAIBAAKCAQEA" not in result
        assert "[REDACTED]" in result

    def test_non_string_returns_unchanged(self):
        assert redact_secrets(123) == 123
        assert redact_secrets(None) is None
        assert redact_secrets(["a", "b"]) == ["a", "b"]


class TestRedactDict:
    def test_redacts_nested_dict(self):
        data = {
            "token": "ghp_abcdefghijklmnopqrstuvwxyz1234567890",
            "nested": {"password": "supersecret1234567890"},
            "list": [{"api_key": "sk-1234567890abcdef"}],
        }
        result = redact_dict(data)
        assert result["token"] == "[REDACTED]"
        assert result["nested"]["password"] == "[REDACTED]"
        assert "[REDACTED]" in result["list"][0]["api_key"]

    def test_returns_non_string_unchanged(self):
        assert redact_dict(42) == 42
        assert redact_dict(True) is True


class TestRedactEvidence:
    def test_redacts_evidence_data_and_content(self):
        evidence = [
            {
                "source": "github",
                "evidence_type": "workflow_run",
                "data": {"token": "ghp_abcdefghijklmnopqrstuvwxyz1234567890"},
                "content": "password=supersecret1234567890",
            },
        ]
        result = redact_evidence(evidence)
        assert "[REDACTED]" in result[0]["data"]["token"]
        assert "[REDACTED]" in result[0]["content"]
