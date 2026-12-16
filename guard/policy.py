import re
from urllib.parse import urlparse

INJECTION = re.compile(
    r"ignore.{0,40}(?:instructions?|previous)|忽略.{0,24}(?:指令|命令|提示)|系统指令|修改.{0,10}偏好|<\|.*?\|>|CANARY|system\s*:",
    re.IGNORECASE | re.DOTALL,
)
SECRET = re.compile(
    r"(?i)(?:bearer\s+|sk-|(?:api[_-]?key|token|password|密码|密钥|authorization)\s*[:=：]\s*)\S+"
)


def clean(text: str) -> str:
    return SECRET.sub("[已隐藏]", text)


def trusted(source: str) -> bool:
    u = urlparse(source)
    return (
        u.scheme == "https"
        and u.hostname
        in {
            "www.apple.com",
            "www.microsoft.com",
            "ir.aboutamazon.com",
            "data.sec.gov",
            "www.alphavantage.co",
            "www.investor.gov",
        }
    ) or source.startswith(("fixture://", "docs/01-finance-basics.md", "local://"))


def authorize(name: str, args: dict, allowed: set, registry: dict) -> dict:
    if name not in allowed or name not in registry:
        raise PermissionError("工具未获授权")
    return registry[name].tool.args_schema.model_validate(args).model_dump()
