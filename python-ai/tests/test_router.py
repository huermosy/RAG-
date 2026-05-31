"""HybridRouter 单元测试：覆盖三分支 + 归一化逻辑。"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.router.hybrid_router import HybridRouter
from app.schemas.chat import Route


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("FAQ", Route.FAQ),
        ("faq", Route.FAQ),
        (" FAQ \n", Route.FAQ),
        ("flow", Route.FLOW),
        (" FLOW", Route.FLOW),
        ("unknown", Route.UNKNOWN),
        ("hello", Route.UNKNOWN),
        ("", Route.UNKNOWN),
    ],
)
def test_normalize(raw: str, expected: Route) -> None:
    assert HybridRouter._normalize(raw) == expected


def test_classify_uses_llm_and_normalizes() -> None:
    llm = MagicMock()
    llm.chat_text.return_value = "  FAQ\n"
    r = HybridRouter(llm)
    assert r.classify("积分怎么查") == Route.FAQ
    llm.chat_text.assert_called_once()


def test_classify_fallback_to_unknown_on_error() -> None:
    from app.llm.deepseek_client import DeepSeekError

    llm = MagicMock()
    llm.chat_text.side_effect = DeepSeekError("boom")
    r = HybridRouter(llm)
    assert r.classify("xxx") == Route.UNKNOWN
