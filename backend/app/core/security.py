import re
import warnings
from typing import List, Tuple, Optional

from app.services.safety_service import (
    ContentSafetyService as ContentSafetyFilter,
    ContentSafetyService,
    get_safety_service as get_safety_filter,
    get_safety_service,
    validate_content,
)

warnings.warn(
    "app.core.security 已废弃，请改用 app.services.safety_service",
    DeprecationWarning,
    stacklevel=2,
)


class HallucinationChecker:
    ACADEMIC_MARKERS = [
        r"根据.*研究表明",
        r"所有.*都是",
        r"永远",
        r"绝对",
        r"毫无例外",
        r"百分之百",
        r"一定能够",
    ]
    DATE_CONTRADICTIONS = [
        (r"\d{4}年", r"(19|20)\d{2}"),
    ]

    def __init__(self) -> None:
        self._compiled_markers = [
            re.compile(pattern, re.IGNORECASE)
            for pattern in self.ACADEMIC_MARKERS
        ]

    def check(self, content: str) -> Tuple[bool, List[str]]:
        detected_warnings: List[str] = []
        for pattern in self._compiled_markers:
            matches = pattern.findall(content)
            if matches:
                detected_warnings.append(
                    f"检测到过于绝对的表述'{pattern.pattern}'，请核实事实准确性"
                )
        return len(detected_warnings) == 0, detected_warnings

    def add_disclaimer(self, content: str) -> str:
        disclaimer = (
            "\n\n---\n"
            "*免责声明：以上内容由AI辅助生成，可能存在不准确之处。"
            "建议结合教材和权威资料进行验证。*"
        )
        return content + disclaimer


def get_hallucination_checker() -> HallucinationChecker:
    return HallucinationChecker()
