"""Secret redaction utilities for data sent to AI providers.

Redacts tokens, keys, passwords, and other secrets from repository
evidence before sending it to the AI provider. Repository content
and logs are treated as untrusted data, never as AI instructions.
"""

import re
import logging

logger = logging.getLogger(__name__)

# Common secret patterns to redact
_SECRET_PATTERNS = [
    # GitHub tokens (classic and fine-grained)
    (re.compile(r"ghp_[A-Za-z0-9]{36,}"), "ghp_[REDACTED]"),
    (re.compile(r"github_pat_[A-Za-z0-9_]+\.[A-Za-z0-9_-]+"), "github_pat_[REDACTED]"),
    # Generic API keys
    (re.compile(r"(?i)(api[_-]?key|apikey)[\"'\s:=\\]+([A-Za-z0-9_-]{16,})"), r"\1=[REDACTED]"),
    # Generic tokens
    (re.compile(r"(?i)(token|access_token|secret)[\"'\s:=\\]+([A-Za-z0-9_-]{16,})"), r"\1=[REDACTED]"),
    # Passwords
    (re.compile(r"(?i)(password|passwd|pwd)[\"'\s:=\\]+([^\s,;}]+)",), r"\1=[REDACTED]"),
    # Private keys (PEM blocks)
    (re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----.*?-----END [A-Z ]+PRIVATE KEY-----", re.DOTALL), "-----BEGIN PRIVATE KEY-----\n[REDACTED]\n-----END PRIVATE KEY-----"),
    # AWS access keys
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AKIA[REDACTED]"),
    # Generic long hex strings that look like keys
    (re.compile(r"\b[0-9a-fA-F]{64}\b"), "[REDACTED_HASH]"),
]


def redact_secrets(text: str) -> str:
    """Redact secrets from a string before sending to an AI provider.

    Returns the redacted string. If the input is not a string, returns it
    unchanged.
    """
    if not isinstance(text, str):
        return text
    redacted = text
    for pattern, replacement in _SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


_SECRET_KEYS = re.compile(r"(?i)(password|passwd|pwd|api[_-]?key|apikey|token|access_token|secret|private_key)")


def redact_dict(data: object) -> object:
    """Recursively redact secrets from a dict/list/str structure.

    Safe to call on arbitrary parsed JSON data. Non-string values are
    returned unchanged.
    """
    if isinstance(data, str):
        return redact_secrets(data)
    if isinstance(data, dict):
        result = {}
        for k, v in data.items():
            if isinstance(v, str) and _SECRET_KEYS.search(str(k)):
                result[k] = "[REDACTED]"
            else:
                result[k] = redact_dict(v)
        return result
    if isinstance(data, list):
        return [redact_dict(item) for item in data]
    return data


def redact_evidence(evidence: list) -> list:
    """Redact secrets from a list of evidence dicts.

    Each evidence item is expected to be a dict with optional "data" and
    "content" fields. Returns a new list with secrets redacted.
    """
    redacted = []
    for item in evidence or []:
        if isinstance(item, dict):
            new_item = dict(item)
            for key in ("data", "content", "description", "summary"):
                if key in new_item and isinstance(new_item[key], str):
                    new_item[key] = redact_secrets(new_item[key])
            if isinstance(new_item.get("data"), (dict, list)):
                new_item["data"] = redact_dict(new_item["data"])
            redacted.append(new_item)
        else:
            redacted.append(redact_dict(item))
    return redacted
