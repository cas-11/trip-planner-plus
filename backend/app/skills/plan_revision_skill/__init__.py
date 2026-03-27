"""根据用户意见修订现有旅行计划的 skill。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_core.prompts import ChatPromptTemplate

from ...models.schemas import TripPlan

SKILL_FILE = Path(__file__).with_name("SKILL.md")


def _load_skill_markdown() -> str:
    """读取 skill 文档正文，作为 system prompt 的规则来源。"""
    content = SKILL_FILE.read_text(encoding="utf-8")

    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) == 3:
            return parts[2].strip()

    return content.strip()


def _extract_json(text: str) -> dict[str, Any]:
    """兼容模型返回代码块包裹 JSON 的情况。"""
    if "```json" in text:
        start = text.find("```json") + 7
        end = text.find("```", start)
        text = text[start:end].strip()
    elif "```" in text:
        start = text.find("```") + 3
        end = text.find("```", start)
        text = text[start:end].strip()
    elif "{" in text and "}" in text:
        start = text.find("{")
        end = text.rfind("}") + 1
        text = text[start:end]

    return json.loads(text)


def revise_trip_plan(llm, current_plan: TripPlan, revision_request: str) -> TripPlan:
    """根据用户意见修订现有旅行计划。"""
    system_prompt = _load_skill_markdown()

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", system_prompt),
            (
                "human",
                """
当前旅行计划：
{current_plan_json}

用户修改意见：
{revision_request}

输出结构定义：
{schema_json}

请输出一份新的完整 TripPlan JSON，并尽量保留未被要求修改的部分。
""".strip(),
            ),
        ]
    )

    messages = prompt.format_messages(
        current_plan_json=json.dumps(current_plan.model_dump(), ensure_ascii=False, indent=2),
        revision_request=revision_request,
        schema_json=json.dumps(TripPlan.model_json_schema(), ensure_ascii=False, indent=2),
    )
    response = llm.invoke(messages)
    content = response.content if isinstance(response.content, str) else json.dumps(response.content, ensure_ascii=False)
    payload = _extract_json(content)
    return TripPlan.model_validate(payload)
