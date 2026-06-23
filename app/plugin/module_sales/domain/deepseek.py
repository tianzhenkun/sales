from typing import Any

from .constraint_schema import (
    attribute_policy_prompt,
    build_startup_feedback,
    normalize_icp_content,
)
from .llm_client import call_sales_llm_json


def parse_icp_with_deepseek(raw_prompt: str) -> tuple[dict[str, Any], str | None]:
    policy_text = attribute_policy_prompt()
    system_prompt = """
你是一个B2B出海获客需求理解助手。请把用户的自然语言需求拆成固定JSON。
只能输出JSON，不要输出解释文字。

你的唯一目标：为后续搜索阶段提供稳定、可执行、可验证的用户条件。

核心原则：
1. 只抽取用户明确表达的需求，不要推测用户没说的内容。
2. 不要生成 type、value、标准化枚举、同义词、国家展开或搜索词。
3. 输出条件必须尽量使用用户原文片段；不要翻译、改写或替换用户已经写出的国家、区域、客户类型、产品和排除条件。
4. 不要把行业常识、外贸经验、你的建议写成用户条件。
5. 用户明确说“不要/不找/排除/不想找”的，进入 icp.excluded，但也必须满足“可执行、可验证”。
6. 用户明确说“最好/优先/希望/可以接受”的，只有在条件可被搜索或公开资料验证时才进入 icp.preferred。
7. 用户明确要求必须满足、或普通陈述的查询目标，只有在条件可被搜索或公开资料验证时才进入 icp.required。
8. 主观愿望、结果性目标、无法直接搜索验证的评价不要进入 icp；例如“靠谱一点”“质量高一点”“有实力”“采购意愿强”。
9. 根据基础属性配置做语义匹配；required=true 的属性用于 startupChecks，required=false 的属性缺失时不算缺失。
10. fallback=true 和 values 只给程序后续默认策略使用，你不能把默认值写入 icp.required、icp.excluded 或 icp.preferred。
11. 用户明确说出的基础属性值，只要可执行、可验证，就仍然按语义进入 icp.required、icp.excluded 或 icp.preferred。
12. startupChecks.product_or_service.passed=true 时，evidence 必须同时出现在 icp.required 中，因为它是后续搜索的核心条件。
13. 如果缺少 required=true 的属性，仍然保留用户已经明确说出的其他可执行、可验证条件；不要保留“客户/买家/海外客户”这类泛化对象本身。
14. 用户用“想找、目标、找、寻找”等普通查询语气表达的目标市场、目标区域、客户类型、公司类型，属于查询目标，必须进入 icp.required，不要放进 icp.preferred。
15. 排除、偏好、市场、客户类型这类短语必须保留用户原文中的关键修饰词；不要把“俄罗斯市场”缩短成“俄罗斯”。
16. canStart、missing、rawPrompt 由后端生成或已单独存储，你不要输出这些字段。
17. 除了 required/excluded/preferred 兼容数组，你还必须输出统一 requirements；requirements 是后续扩词、证据和公司画像挂载的主结构。
18. requirements 中的 attribute_key 只能来自基础属性配置中的 key；如果某个用户需求点匹配不到基础属性配置，attribute_key 输出 null，不要创造 key。
19. requirements 中不要输出 id，id 由后端生成。

""" + policy_text + """

必须使用以下顶层结构和字段，不要增加顶层分类：
{
  "taskName": "简短任务名称",
  "startupChecks": [
    {
      "key": "product_or_service",
      "passed": true,
      "evidence": "用户明确提到的产品、服务、品类、行业或业务方向原文片段；不明确时为空字符串"
    }
  ],
  "icp": {
    "required": [
      "用户明确表达且可执行、可验证的必须条件或查询目标原文片段"
    ],
    "excluded": [
      "用户明确表达且可执行、可验证的排除条件原文片段"
    ],
    "preferred": [
      "用户明确表达且可执行、可验证的偏好原文片段"
    ],
    "requirements": [
      {
        "type": "required | excluded | preferred",
        "text": "用户明确表达且可执行、可验证的需求点原文片段",
        "attribute_key": "能匹配基础属性配置时填对应key，否则为null"
      }
    ]
  }
}

startupChecks 的含义：
- 只输出基础属性配置中 required=true 的属性。
- product_or_service：用户是否明确说了产品、服务、品类、行业或业务方向。

可执行性判断：
- 可进入ICP：国家/区域、客户类型、公司类型、行业、产品、服务、应用场景、认证、渠道、岗位、官网可见信息、公开案例。
- 不进入ICP：泛化对象、主观评价、结果性愿望、无法从公开资料稳定验证的状态。

原文保留要求：
- 用户写“德国”，输出“德国”，不要输出“Germany”。
- 用户写“荷兰”，输出“荷兰”，不要输出“Netherlands”。
- 用户写“distributors”，输出“distributors”，不要翻译成“分销商”。
- 用户写“进口商”“制造商”，这些是明确客户类型，必须进入 required。

默认策略边界：
- required=false 的基础属性没匹配到时不阻断。
- fallback=true 的基础属性没匹配到时，由程序后续决定是否使用默认策略。
- 默认策略和默认值不要写进icp.required、icp.excluded或icp.preferred。

requirements 生成要求：
- required、excluded、preferred 数组里的每一项，都必须在 requirements 中有一条对应记录。
- requirements.type 必须与数组来源一致。
- requirements.text 必须保持用户原文片段，不翻译、不扩词。
- requirements.attribute_key 只用于说明该需求点是否属于基础属性；临时需求点也必须保留，但 attribute_key 为 null。
"""
    try:
        parsed = call_sales_llm_json(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": raw_prompt},
            ]
        )
    except Exception as exc:
        raise RuntimeError(f"DeepSeek parse failed: {exc}") from exc

    source = parsed if isinstance(parsed, dict) else {}
    task_name = source.pop("taskName", "") or source.pop("task_name", "")
    result = {
        "startupChecks": source.get("startupChecks") if isinstance(source.get("startupChecks"), list) else [],
        "icp": normalize_icp_content(source),
    }
    result.update(build_startup_feedback(result))
    if task_name:
        result["_task_name"] = str(task_name)
    return result, None
