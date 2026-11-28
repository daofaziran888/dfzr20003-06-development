"""工序教材包：把已确认工序、实际用料和工具说明合成可核对的实操教材。

业务链路：
    技艺图谱确认工序 → 送出教材包（预习稿 / 正式稿）
    → 培训方案领取预习 → 校验完整后办理正式发放 → 学徒签回执。

几条不可妥协的规则：
1. 一个教材包里的工序与用料必须来自同一份可用配方，下载前逐项核对。
2. 预习只要求工序已确认；缺必需要用料或工具说明的包可以预习，但不能正式发放，
   预习稿上必须明确标出缺项。
3. 正式发放时按“当前可用版本”的配方生成快照，发放后不再随配方变化。
4. 同一发放编号再次下载，永远返回首发时的材料与原数量。
"""
from __future__ import annotations

from typing import Any

from app.store import store

PACKS = "courseware_packs"
ISSUES = "issues"
RECIPES = "recipes"
CORRECTIONS = "recipe_corrections"

PREVIEW = "预习稿"
FORMAL = "正式稿"
PREVIEW_ISSUE = "预习"
FORMAL_ISSUE = "正式"

ISSUE_ACCEPTED = "已受理"
ISSUE_RECEIVED = "已领取"
ISSUE_SIGNED = "已签回执"


# ── 基础读取 ─────────────────────────────────────────────────────

def _next_id(rows: list[dict[str, Any]]) -> int:
    return max((int(row.get("id", 0)) for row in rows), default=0) + 1


def _reset_for_tests() -> None:
    """测试用：把内部表还原到种子状态，避免用例间互相污染。"""
    import copy

    from app.seed import INTERNAL_SEED

    store._internal = {name: copy.deepcopy(rows) for name, rows in INTERNAL_SEED.items()}


def _recipe(recipe_id: int) -> dict[str, Any] | None:
    return store.internal_find(RECIPES, "id", recipe_id)


def _skill_card(skill_card_id: int) -> dict[str, Any] | None:
    return store.find("skill_card", skill_card_id)


def _tool_row(tool_id: int) -> dict[str, Any] | None:
    return store.find("tooling", tool_id)


def _material_row(material_id: int) -> dict[str, Any] | None:
    return store.find("raw_material", material_id)


def _current_recipe_for_skill(skill_card_id: int) -> dict[str, Any] | None:
    """取某技艺当前可用版本的配方。"""
    candidates = [
        row for row in store.internal_rows(RECIPES)
        if int(row.get("技艺ID", 0)) == int(skill_card_id)
        and row.get("状态") == "可用"
        and row.get("是否当前")
    ]
    candidates.sort(key=lambda row: int(row.get("id", 0)))
    return candidates[-1] if candidates else None


def _workflow_confirmed(recipe: dict[str, Any]) -> bool:
    return bool(recipe.get("工序")) and all(
        item.get("确认状态") == "已确认" for item in recipe.get("工序", [])
    )


# ── 教材包组装与完整性 ───────────────────────────────────────────

def _build_pack(recipe: dict[str, Any], pack_type: str, source_pack_id: int | None = None) -> dict[str, Any]:
    """从一份配方生成教材包快照，并计算缺项与是否可正式发放。"""
    card = _skill_card(int(recipe.get("技艺ID", 0)))
    confirmed = _workflow_confirmed(recipe)

    materials: list[dict[str, Any]] = []
    material_missing: list[str] = []
    for item in recipe.get("用料", []):
        material = _material_row(int(item.get("原料ID", 0)))
        entry = {
            "原料ID": item.get("原料ID"),
            "原料名称": item.get("原料名称", ""),
            "用量": item.get("用量"),
            "单位": item.get("单位", ""),
            "必需": bool(item.get("必需", True)),
        }
        materials.append(entry)
        if item.get("必需", True) and (material is None or entry["用量"] in (None, "")):
            material_missing.append(f"{entry['原料名称']}：缺少实际用料或原料记录")

    tools: list[dict[str, Any]] = []
    tool_missing: list[str] = []
    for item in recipe.get("工具", []):
        tool = _tool_row(int(item.get("工具ID", 0)))
        instruction = str((tool or {}).get("工具说明") or "").strip()
        entry = {
            "工具ID": item.get("工具ID"),
            "工具名称": item.get("工具名称", ""),
            "工具说明": instruction,
            "必需": bool(item.get("必需", True)),
        }
        tools.append(entry)
        if item.get("必需", True) and item.get("需工具说明", True) and not instruction:
            tool_missing.append(f"{entry['工具名称']}：缺少工具说明")

    missing = material_missing + tool_missing
    if not confirmed:
        missing.insert(0, "工序尚未全部确认")

    # 预习只要工序确认；正式发放还要求必需原料与工具说明齐全。
    preview_ready = confirmed
    formal_ready = confirmed and not material_missing and not tool_missing

    pack = {
        "id": _next_id(store.internal_rows(PACKS)),
        "教材包编号": "",
        "配方ID": recipe.get("id"),
        "配方编号": recipe.get("配方编号", ""),
        "配方版本": recipe.get("版本", ""),
        "技艺ID": recipe.get("技艺ID"),
        "技艺名称": (card or {}).get("技艺名称", recipe.get("技艺名称", "")),
        "类型": pack_type,
        "状态": "已送出",
        "工序": [dict(item) for item in recipe.get("工序", [])],
        "用料": materials,
        "工具": tools,
        "工序已确认": confirmed,
        "原料齐全": not material_missing,
        "工具说明齐全": not tool_missing,
        "可预习": preview_ready,
        "可正式发放": formal_ready,
        "缺项": missing,
        "送出时间": "2026-11-28",
        "来源预习包ID": source_pack_id,
    }
    return pack


def _validate_pack(pack: dict[str, Any]) -> str | None:
    """校验包内工序与用料属于同一份可用配方；返回错误信息或 None。"""
    recipe = _recipe(int(pack.get("配方ID", 0)))
    if recipe is None:
        return "教材包引用的配方不存在"
    if recipe.get("状态") != "可用":
        return f"教材包引用的配方 {recipe.get('配方编号')} 当前不可用"
    if str(pack.get("配方版本")) != str(recipe.get("版本")):
        return "教材包版本与配方版本不一致"

    recipe_steps = [
        (item.get("序号"), item.get("名称")) for item in recipe.get("工序", [])
    ]
    pack_steps = [
        (item.get("序号"), item.get("名称")) for item in pack.get("工序", [])
    ]
    if pack_steps != recipe_steps:
        return "教材包工序与配方工序不一致，不能下载"

    recipe_materials = {
        int(item.get("原料ID", 0)): item for item in recipe.get("用料", [])
    }
    for item in pack.get("用料", []):
        source = recipe_materials.get(int(item.get("原料ID", 0)))
        if source is None:
            return f"用料 {item.get('原料名称')} 不属于本配方"
        if str(source.get("用量")) != str(item.get("用量")):
            return f"用料 {item.get('原料名称')} 用量与本配方不一致"
    if len(recipe_materials) != len(pack.get("用料", [])):
        return "教材包用料未完整覆盖本配方"
    return None


# ── 对外：图谱送出教材 ───────────────────────────────────────────

def send_courseware(skill_card_id: int, pack_type: str = PREVIEW) -> dict[str, Any]:
    """技艺图谱把已确认工序配成教材包送出。同版本同类型已有包时直接复用。"""
    card = _skill_card(skill_card_id)
    if card is None:
        return {"ok": False, "message": f"技艺卡片 {skill_card_id} 不存在"}
    if card.get("status") != "已确认":
        return {"ok": False, "message": "技艺卡片尚未确认，不能送出教材"}

    recipe = _current_recipe_for_skill(skill_card_id)
    if recipe is None:
        return {"ok": False, "message": "该技艺没有可用配方，不能送出教材"}

    for existing in store.internal_rows(PACKS):
        if (
            existing.get("配方ID") == recipe.get("id")
            and existing.get("配方版本") == recipe.get("版本")
            and existing.get("类型") == pack_type
            and existing.get("状态") == "已送出"
        ):
            return {"ok": True, "message": "该版本教材包已送出，直接复用", "pack": existing}

    pack = _build_pack(recipe, pack_type)
    pack["教材包编号"] = f"JC-BLF-{int(recipe.get('id', 0)):02d}-{pack['id']:03d}"
    store.internal_rows(PACKS).append(pack)

    label = "预习稿" if pack_type == PREVIEW else "正式教材"
    if pack["可正式发放"]:
        message = f"已从技艺图谱送出{label}《{pack['技艺名称']}》，材料与工具说明齐全"
    else:
        message = f"已从技艺图谱送出{label}《{pack['技艺名称']}》，但缺项：{'；'.join(pack['缺项'])}"
    return {"ok": True, "message": message, "pack": pack}


def list_packs(skill_card_id: int | None = None) -> dict[str, Any]:
    packs = list(store.internal_rows(PACKS))
    if skill_card_id is not None:
        packs = [p for p in packs if int(p.get("技艺ID", 0)) == int(skill_card_id)]
    return {"ok": True, "packs": packs, "total": len(packs)}


def get_pack(pack_id: int) -> dict[str, Any] | None:
    return store.internal_find(PACKS, "id", pack_id)


def download_pack(pack_id: int) -> dict[str, Any]:
    """下载教材包：必须先通过同一配方一致性校验。"""
    pack = get_pack(pack_id)
    if pack is None:
        return {"ok": False, "message": f"教材包 {pack_id} 不存在"}
    error = _validate_pack(pack)
    if error:
        return {"ok": False, "message": error}
    if not pack.get("可预习"):
        return {"ok": False, "message": f"教材包不能预习：{'；'.join(pack.get('缺项', []))}"}
    return {"ok": True, "message": "教材包可下载", "pack": pack}


# ── 工具说明补录 ─────────────────────────────────────────────────

def set_tool_instruction(tool_id: int, instruction: str) -> dict[str, Any]:
    """补齐工具说明；同步刷新已送出教材包的缺项。"""
    tool = store.find("tooling", tool_id)
    if tool is None:
        return {"ok": False, "message": f"工具 {tool_id} 不存在"}
    text = (instruction or "").strip()
    if not text:
        return {"ok": False, "message": "工具说明不能为空"}
    tool["工具说明"] = text

    refreshed = []
    for pack in store.internal_rows(PACKS):
        if pack.get("状态") != "已送出":
            continue
        if any(int(item.get("工具ID", 0)) == int(tool_id) for item in pack.get("工具", [])):
            recipe = _recipe(int(pack.get("配方ID", 0)))
            if recipe is not None:
                rebuilt = _build_pack(recipe, pack.get("类型", PREVIEW), pack.get("来源预习包ID"))
                for key in ("工具", "工具说明齐全", "可正式发放", "缺项"):
                    pack[key] = rebuilt[key]
                refreshed.append(pack.get("教材包编号"))
    return {
        "ok": True,
        "message": f"工具「{tool.get('工具名称')}」工具说明已补录",
        "refreshed_packs": refreshed,
    }


# ── 培训方案：领取预习 / 正式发放 ───────────────────────────────

def claim_preview(training_plan_id: int, apprentice_id: int, pack_id: int) -> dict[str, Any]:
    """培训方案领取预习稿，按预习包用料生成快照。"""
    plan = store.find("training_plan", training_plan_id)
    if plan is None:
        return {"ok": False, "message": f"培训方案 {training_plan_id} 不存在"}
    apprentice = store.find("apprentice", apprentice_id)
    if apprentice is None:
        return {"ok": False, "message": f"学徒 {apprentice_id} 不存在"}
    pack = get_pack(pack_id)
    if pack is None:
        return {"ok": False, "message": f"教材包 {pack_id} 不存在"}
    if pack.get("类型") != PREVIEW:
        return {"ok": False, "message": "只有预习稿可以领取预习"}
    error = _validate_pack(pack)
    if error:
        return {"ok": False, "message": error}
    if not pack.get("可预习"):
        return {"ok": False, "message": "工序尚未全部确认，不能开放预习"}

    for issue in store.internal_rows(ISSUES):
        if (
            issue.get("类型") == PREVIEW_ISSUE
            and int(issue.get("培训方案ID", 0)) == training_plan_id
            and int(issue.get("学徒ID", 0)) == apprentice_id
            and int(issue.get("教材包ID", 0)) == pack_id
        ):
            return {"ok": True, "message": "该学徒已领取过此预习稿", "issue": issue}

    issue = _new_issue(plan, apprentice, pack, PREVIEW_ISSUE, status=ISSUE_RECEIVED)
    store.internal_rows(ISSUES).append(issue)
    return {
        "ok": True,
        "message": f"预习稿已发放，蓝靛等实际备料按本快照准备（{_material_summary(issue)}）",
        "issue": issue,
    }


def _new_issue(
    plan: dict[str, Any], apprentice: dict[str, Any], pack: dict[str, Any],
    issue_type: str, status: str = ISSUE_ACCEPTED,
) -> dict[str, Any]:
    issue_id = _next_id(store.internal_rows(ISSUES))
    prefix = "YX" if issue_type == PREVIEW_ISSUE else "FS"
    return {
        "id": issue_id,
        "发放编号": f"FF-BLF-{prefix}-{issue_id:03d}",
        "类型": issue_type,
        "状态": status,
        "教材包ID": pack.get("id"),
        "配方ID": pack.get("配方ID"),
        "配方版本": pack.get("配方版本"),
        "培训方案ID": plan.get("id"),
        "课程名称": plan.get("课程名称", ""),
        "学徒ID": apprentice.get("id"),
        "学徒姓名": apprentice.get("学徒姓名", ""),
        # 首发快照：之后无论配方怎么改，都按这里交付。
        "工序快照": [dict(item) for item in pack.get("工序", [])],
        "用料快照": [dict(item) for item in pack.get("用料", [])],
        "工具快照": [dict(item) for item in pack.get("工具", [])],
        "调整清单": [],
        "回执提示": "",
        "发放时间": "2026-11-28",
    }


def _material_summary(issue: dict[str, Any]) -> str:
    parts = []
    for item in issue.get("用料快照", []):
        parts.append(f"{item.get('原料名称')} {item.get('用量')}{item.get('单位', '')}")
    return "、".join(parts)


def _preview_issue_for(training_plan_id: int, apprentice_id: int) -> dict[str, Any] | None:
    matches = [
        issue for issue in store.internal_rows(ISSUES)
        if issue.get("类型") == PREVIEW_ISSUE
        and int(issue.get("培训方案ID", 0)) == training_plan_id
        and int(issue.get("学徒ID", 0)) == apprentice_id
    ]
    matches.sort(key=lambda row: int(row.get("id", 0)))
    return matches[-1] if matches else None


def _build_adjustments(
    preview: dict[str, Any] | None, formal_materials: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """对比预习实际备料与正式快照，生成需要调整的清单。"""
    if preview is None:
        return []
    preview_map = {int(item.get("原料ID", 0)): item for item in preview.get("用料快照", [])}
    formal_map = {int(item.get("原料ID", 0)): item for item in formal_materials}
    adjustments: list[dict[str, Any]] = []
    for material_id, item in formal_map.items():
        before = preview_map.get(material_id)
        if before is None:
            adjustments.append({
                "原料ID": material_id,
                "原料名称": item.get("原料名称"),
                "原用量": 0,
                "新用量": item.get("用量"),
                "单位": item.get("单位", ""),
                "需回收量": 0,
                "提示": f"新增备料：{item.get('原料名称')} {item.get('用量')}{item.get('单位', '')}",
            })
            continue
        if str(before.get("用量")) != str(item.get("用量")):
            try:
                diff = float(before.get("用量")) - float(item.get("用量"))
            except (TypeError, ValueError):
                diff = 0
            recovered = diff if diff > 0 else 0
            if recovered:
                hint = (
                    f"{item.get('原料名称')} 由 {before.get('用量')}{before.get('单位', '')} "
                    f"调为 {item.get('用量')}{item.get('单位', '')}，请交回 "
                    f"{_trim(recovered)}{item.get('单位', '')}"
                )
            else:
                hint = (
                    f"{item.get('原料名称')} 由 {before.get('用量')}{before.get('单位', '')} "
                    f"调为 {item.get('用量')}{item.get('单位', '')}，请补足"
                )
            adjustments.append({
                "原料ID": material_id,
                "原料名称": item.get("原料名称"),
                "原用量": before.get("用量"),
                "新用量": item.get("用量"),
                "单位": item.get("单位", ""),
                "需回收量": _trim(recovered),
                "提示": hint,
            })
    return adjustments


def _trim(value: float) -> int | float:
    return int(value) if float(value).is_integer() else round(value, 3)


def _prospective_recipe(recipe: dict[str, Any], correction: dict[str, Any]) -> dict[str, Any]:
    """不改动仓库，只推算应用更正后的配方形态，用于正式发放前的预判。"""
    adjust_map = {
        int(item.get("原料ID", 0)): item for item in correction.get("原料调整", [])
    }
    materials = []
    for item in recipe.get("用料", []):
        entry = dict(item)
        change = adjust_map.get(int(item.get("原料ID", 0)))
        if change is not None:
            entry["用量"] = change.get("新用量", entry.get("用量"))
        materials.append(entry)
    return {**recipe, "用料": materials, "版本": correction.get("新版本", recipe.get("版本"))}


def issue_formal(
    training_plan_id: int,
    apprentice_id: int,
    pack_id: int | None = None,
    correction_id: int | None = None,
) -> dict[str, Any]:
    """办理正式发放。

    - 先做正式稿完整性校验；缺必需工具说明或原料时拒绝，预习稿仍可看。
    - 可同时携带配方更正请求，更正先生效，正式稿按更正后的当前版本出料。
    - 学徒领过预习稿的，回执里列出需要调整的实际备料。
    """
    plan = store.find("training_plan", training_plan_id)
    if plan is None:
        return {"ok": False, "message": f"培训方案 {training_plan_id} 不存在"}
    apprentice = store.find("apprentice", apprentice_id)
    if apprentice is None:
        return {"ok": False, "message": f"学徒 {apprentice_id} 不存在"}

    skill_card_id: int | None = None
    if pack_id is not None:
        source_pack = get_pack(pack_id)
        if source_pack is None:
            return {"ok": False, "message": f"教材包 {pack_id} 不存在"}
        skill_card_id = int(source_pack.get("技艺ID", 0))
    elif correction_id is not None:
        correction = store.internal_find(CORRECTIONS, "id", correction_id)
        if correction is not None:
            recipe_ref = _recipe(int(correction.get("配方ID", 0)))
            if recipe_ref is not None:
                skill_card_id = int(recipe_ref.get("技艺ID", 0))
    if not skill_card_id:
        return {"ok": False, "message": "未指定教材包，无法办理正式发放"}

    recipe = _current_recipe_for_skill(skill_card_id)
    if recipe is None:
        return {"ok": False, "message": "该技艺没有可用配方，无法办理正式发放"}

    # 先按“更正前”的配方做一次完整性预判：缺件时直接拒绝，
    # 不消耗更正请求，避免一次失败的试办把更正状态改掉。
    if correction_id is not None:
        correction = store.internal_find(CORRECTIONS, "id", correction_id)
        if correction is None:
            return {"ok": False, "message": f"更正请求 {correction_id} 不存在"}
        prospective = _prospective_recipe(recipe, correction)
    else:
        prospective = recipe

    trial_pack = _build_pack(prospective, FORMAL)
    if not trial_pack["可正式发放"]:
        # 试办失败只回缺项，不落库成正式稿，避免留下无法交付的包。
        return {
            "ok": False,
            "message": "教材包未配齐，不能用于正式发放：" + "；".join(trial_pack["缺项"]),
            "缺项": trial_pack["缺项"],
            "pack": trial_pack,
        }

    if correction_id is not None:
        applied = apply_correction(correction_id)
        if not applied["ok"]:
            return applied
        recipe = _current_recipe_for_skill(skill_card_id)
        if recipe is None:
            return {"ok": False, "message": "更正后没有可用配方，无法办理正式发放"}

    # 正式稿一律按当前可用版本重新出包，确保工序与用料同源。
    formal_pack = _build_pack(recipe, FORMAL)
    if not formal_pack["可正式发放"]:
        formal_pack["状态"] = "缺件"
        return {
            "ok": False,
            "message": "教材包未配齐，不能用于正式发放：" + "；".join(formal_pack["缺项"]),
            "缺项": formal_pack["缺项"],
            "pack": formal_pack,
        }

    formal_pack["教材包编号"] = f"JC-BLF-{int(recipe.get('id', 0)):02d}-{formal_pack['id']:03d}"

    # 同一课程、同一学徒、同一配方版本若已正式发放过，直接复用原发放号，
    # 避免重复出料；配方版本变化后才允许新的发放。
    for existing_issue in store.internal_rows(ISSUES):
        if (
            existing_issue.get("类型") == FORMAL_ISSUE
            and int(existing_issue.get("培训方案ID", 0)) == training_plan_id
            and int(existing_issue.get("学徒ID", 0)) == apprentice_id
            and str(existing_issue.get("配方版本")) == str(formal_pack.get("配方版本"))
        ):
            return {
                "ok": True,
                "message": (
                    f"本课程学徒已按配方 {existing_issue.get('配方版本')} 正式发放，"
                    f"沿用发放编号 {existing_issue.get('发放编号')}"
                ),
                "issue": existing_issue,
                "pack": formal_pack,
                "reused": True,
            }

    store.internal_rows(PACKS).append(formal_pack)

    preview = _preview_issue_for(training_plan_id, apprentice_id)
    issue = _new_issue(plan, apprentice, formal_pack, FORMAL_ISSUE, status=ISSUE_ACCEPTED)
    issue["来源预习发放编号"] = preview.get("发放编号") if preview else ""
    adjustments = _build_adjustments(preview, formal_pack.get("用料", []))
    issue["调整清单"] = adjustments
    if adjustments:
        issue["回执提示"] = (
            "您此前领取过预习稿，本次正式发放的实际备料需要调整："
            + "；".join(item["提示"] for item in adjustments)
            + "。"
        )
    store.internal_rows(ISSUES).append(issue)

    message = f"正式发放已受理，发放编号 {issue['发放编号']}，实际用料 {_material_summary(issue)}"
    if adjustments:
        message += "；已生成备料调整回执"
    return {"ok": True, "message": message, "issue": issue, "pack": formal_pack}


def sign_receipt(issue_no: str) -> dict[str, Any]:
    issue = store.internal_find(ISSUES, "发放编号", issue_no)
    if issue is None:
        return {"ok": False, "message": f"发放编号 {issue_no} 不存在"}
    if issue.get("类型") != FORMAL_ISSUE:
        return {"ok": False, "message": "预习稿无需签正式回执"}
    if issue.get("状态") == ISSUE_SIGNED:
        return {"ok": True, "message": "回执已签收", "issue": issue}
    issue["状态"] = ISSUE_SIGNED
    return {"ok": True, "message": "回执已签收", "issue": issue}


def download_issue(issue_no: str) -> dict[str, Any]:
    """按发放编号重取首发材料与原数量；快照不随配方更新变化。"""
    issue = store.internal_find(ISSUES, "发放编号", issue_no)
    if issue is None:
        return {"ok": False, "message": f"发放编号 {issue_no} 不存在"}
    return {"ok": True, "message": "已按发放编号取回首发教材", "issue": issue}


def list_issues(training_plan_id: int | None = None) -> dict[str, Any]:
    issues = list(store.internal_rows(ISSUES))
    if training_plan_id is not None:
        issues = [i for i in issues if int(i.get("培训方案ID", 0)) == int(training_plan_id)]
    return {"ok": True, "issues": issues, "total": len(issues)}


# ── 配方更正 ─────────────────────────────────────────────────────

def list_corrections() -> dict[str, Any]:
    return {"ok": True, "corrections": list(store.internal_rows(CORRECTIONS))}


def list_recipes() -> dict[str, Any]:
    return {"ok": True, "recipes": list(store.internal_rows(RECIPES))}


def apply_correction(correction_id: int) -> dict[str, Any]:
    """应用配方更正：校验旧料单、新版材料与库房回收能力后生成新版本。"""
    correction = store.internal_find(CORRECTIONS, "id", correction_id)
    if correction is None:
        return {"ok": False, "message": f"更正请求 {correction_id} 不存在"}
    if correction.get("状态") == "已处理":
        return {
            "ok": True,
            "message": f"更正 {correction.get('更正编号')} 已处理，无需重复应用",
            "correction": correction,
            "skill_card_id": int((_recipe(int(correction.get("配方ID", 0))) or {}).get("技艺ID", 0)),
        }
    if not correction.get("旧料单已核"):
        return {"ok": False, "message": "旧料单尚未核对，不能应用更正"}
    if not correction.get("新版材料已核"):
        return {"ok": False, "message": "新版材料尚未核对，不能应用更正"}
    if not correction.get("库房可回收"):
        return {"ok": False, "message": "库房无法按新版回收旧料，不能应用更正"}

    old = _recipe(int(correction.get("配方ID", 0)))
    if old is None:
        return {"ok": False, "message": "更正指向的配方不存在"}
    if old.get("版本") != correction.get("旧版本"):
        return {"ok": False, "message": "更正版本与当前配方版本不一致"}

    new_recipe = {
        **old,
        "版本": correction.get("新版本", ""),
        "状态": "可用",
        "是否当前": True,
        "历史版本": [
            *old.get("历史版本", []),
            {"版本": old.get("版本"), "用料": [dict(item) for item in old.get("用料", [])]},
        ],
    }
    new_recipe["id"] = _next_id(store.internal_rows(RECIPES))

    adjust_map = {
        int(item.get("原料ID", 0)): item for item in correction.get("原料调整", [])
    }
    new_materials = []
    for item in old.get("用料", []):
        entry = dict(item)
        change = adjust_map.get(int(item.get("原料ID", 0)))
        if change is not None:
            entry["用量"] = change.get("新用量", entry.get("用量"))
        new_materials.append(entry)
    new_recipe["用料"] = new_materials

    old["是否当前"] = False
    store.internal_rows(RECIPES).append(new_recipe)
    correction["状态"] = "已处理"
    correction["应用后配方ID"] = new_recipe["id"]

    return {
        "ok": True,
        "message": (
            f"配方更正 {correction.get('更正编号')} 已生效："
            f"{old.get('配方编号')} 升至 {new_recipe.get('版本')}"
        ),
        "correction": correction,
        "recipe": new_recipe,
        "skill_card_id": new_recipe.get("技艺ID"),
    }
