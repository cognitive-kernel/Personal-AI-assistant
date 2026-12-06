"""Research-owned conservative factual domain classification."""
import platform
import re

_FACTUAL_TOPIC_DOMAINS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("sql_server", re.compile(r"(?i)\bsql\s*server\b|\bt-sql\b")),
    ("windows_server", re.compile(r"(?i)\bwindows server\b|\bmcse\b")),
    ("mikrotik_routeros", re.compile(r"(?i)\bmikrotik\b|\brouteros\b")),
    ("vmware_esxi", re.compile(r"(?i)\bvmware\b|\besxi\b")),
    ("mysql", re.compile(r"(?i)\bmysql\b")),
    ("sqlite", re.compile(r"(?i)\bsqlite\b")),
    ("python", re.compile(r"(?i)\bpython\b|پایتون")),
    ("rust", re.compile(r"(?i)\brust\b")),
    ("javascript", re.compile(r"(?i)\bjavascript\b|\btypescript\b")),
    ("docker", re.compile(r"(?i)\bdocker\b")),
    ("linux", re.compile(r"(?i)\blinux\b|\bubuntu\b|\bdebian\b")),
    ("cisco_networking", re.compile(r"(?i)\bcisco\b|\bios-xe\b")),
    ("android", re.compile(r"(?i)\bandroid\b")),
    ("ios", re.compile(r"(?i)\bios(?:\s|$)|\bswiftui\b")),
    ("forex_metatrader", re.compile(r"(?i)\bforex\b|\bmetatrader\b|\bmql[45]\b")),
)


def _factual_domain_for_topic(topic: str) -> tuple[str, str, str] | None:
    matches = [name for name, pattern in _FACTUAL_TOPIC_DOMAINS if pattern.search(topic)]
    if len(matches) != 1:
        return None
    environment_name = matches[0]
    if environment_name == "python":
        explicit_python = re.search(r"(?i)\bpython\s*(\d+\.\d+(?:\.\d+)?)", topic)
        if explicit_python:
            return environment_name, explicit_python.group(1), "explicit_topic_version"
        return environment_name, platform.python_version(), "runtime"
    version_patterns = {
        "sql_server": r"(?i)\bsql\s*server\s*(20(?:16|17|19|22|25))\b",
        "windows_server": r"(?i)\bwindows server\s*(20(?:16|19|22|25))\b",
        "mikrotik_routeros": r"(?i)\brouteros\s*(?:v)?(\d+(?:\.\d+)*)",
        "vmware_esxi": r"(?i)\besxi\s*(?:v)?(\d+(?:\.\d+)*)",
        "mysql": r"(?i)\bmysql\s*(?:v)?(\d+(?:\.\d+)*)",
        "sqlite": r"(?i)\bsqlite\s*(?:v)?(\d+(?:\.\d+)*)",
        "rust": r"(?i)\brust\s*(?:v)?(\d+\.\d+(?:\.\d+)?)",
        "javascript": r"(?i)\becmascript\s*(20\d{2})",
    }
    match = re.search(version_patterns.get(environment_name, r"(?!)"), topic)
    version = match.group(1) if match else "unspecified"
    specificity = "explicit_topic_version" if match else "not_specified"
    return environment_name, version, specificity
