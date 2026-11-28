"""工序教材路由：图谱送出教材、教材包下载、培训方案预习与正式发放。

接口按业务动作命名，统一返回 { ok, message, ... }，与资源路由的动作契约一致。
"""
from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.services import courseware

router = APIRouter(prefix="/api/courseware", tags=["工序教材"])


class SendPayload(BaseModel):
    skill_card_id: int
    pack_type: str = "预习稿"


class ToolInstructionPayload(BaseModel):
    instruction: str


class ClaimPreviewPayload(BaseModel):
    training_plan_id: int
    apprentice_id: int
    pack_id: int


class FormalIssuePayload(BaseModel):
    training_plan_id: int
    apprentice_id: int
    pack_id: int | None = None
    correction_id: int | None = None


class SignPayload(BaseModel):
    issue_no: str = Field(min_length=1)


class CorrectionPayload(BaseModel):
    correction_id: int


# ── 图谱送出教材 ─────────────────────────────────────────────────

@router.post("/send")
def send_courseware(payload: SendPayload) -> dict[str, Any]:
    """技艺图谱把已确认工序配成教材包送出（预习稿/正式稿）。"""
    result = courseware.send_courseware(payload.skill_card_id, payload.pack_type)
    return result


@router.get("/packs")
def list_packs(skill_card_id: int | None = Query(default=None)) -> dict[str, Any]:
    return courseware.list_packs(skill_card_id)


@router.get("/packs/{pack_id}")
def get_pack(pack_id: int) -> dict[str, Any]:
    pack = courseware.get_pack(pack_id)
    if pack is None:
        raise HTTPException(status_code=404, detail=f"教材包 {pack_id} 不存在")
    return pack


@router.get("/packs/{pack_id}/download")
def download_pack(pack_id: int) -> dict[str, Any]:
    """下载教材包：逐项校验工序与用料属于同一可用配方。"""
    result = courseware.download_pack(pack_id)
    if not result["ok"]:
        raise HTTPException(status_code=409, detail=result["message"])
    return result


def _csv_response(filename: str, header: list[str], rows: list[list[Any]]) -> StreamingResponse:
    output = io.StringIO()
    output.write("﻿")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow([
            "'" + str(value) if str(value or "").startswith(("=", "+", "-", "@")) else value
            for value in row
        ])
    return StreamingResponse(
        iter([output.getvalue()]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/packs/{pack_id}/export")
def export_pack(pack_id: int) -> StreamingResponse:
    """导出可核对的实操教材 CSV：工序、用料、工具逐行落表。"""
    result = courseware.download_pack(pack_id)
    if not result["ok"]:
        raise HTTPException(status_code=409, detail=result["message"])
    pack = result["pack"]
    rows: list[list[Any]] = []
    for step in pack.get("工序", []):
        rows.append(["工序", step.get("序号"), step.get("名称"), step.get("说明"),
                     step.get("确认状态")])
    for item in pack.get("用料", []):
        rows.append(["用料", item.get("原料ID"), item.get("原料名称"),
                     f"{item.get('用量')}{item.get('单位', '')}", "必需" if item.get("必需") else "可选"])
    for tool in pack.get("工具", []):
        rows.append(["工具", tool.get("工具ID"), tool.get("工具名称"),
                     tool.get("工具说明") or "（缺工具说明）",
                     "必需" if tool.get("必需") else "可选"])
    return _csv_response(
        f"{pack.get('教材包编号')}.csv",
        ["类别", "序号/ID", "名称", "说明/用量/工具说明", "状态"],
        rows,
    )


@router.get("/issues/{issue_no}/export")
def export_issue(issue_no: str) -> StreamingResponse:
    """按发放编号导出首发教材（材料与原数量来自首发快照）。"""
    result = courseware.download_issue(issue_no)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["message"])
    issue = result["issue"]
    rows: list[list[Any]] = []
    for step in issue.get("工序快照", []):
        rows.append(["工序", step.get("序号"), step.get("名称"), step.get("说明"), step.get("确认状态")])
    for item in issue.get("用料快照", []):
        rows.append(["用料", item.get("原料ID"), item.get("原料名称"),
                     f"{item.get('用量')}{item.get('单位', '')}", "必需" if item.get("必需") else "可选"])
    for tool in issue.get("工具快照", []):
        rows.append(["工具", tool.get("工具ID"), tool.get("工具名称"),
                     tool.get("工具说明") or "（缺工具说明）", "必需" if tool.get("必需") else "可选"])
    for item in issue.get("调整清单", []):
        rows.append(["备料调整", item.get("原料ID"), item.get("原料名称"),
                     f"{item.get('原用量')}→{item.get('新用量')}{item.get('单位', '')}",
                     f"回收 {item.get('需回收量')}{item.get('单位', '')}"])
    return _csv_response(
        f"{issue.get('发放编号')}.csv",
        ["类别", "序号/ID", "名称", "说明/用量", "状态"],
        rows,
    )


# ── 工具说明补录 ─────────────────────────────────────────────────

@router.post("/tooling/{tool_id}/instruction")
def set_tool_instruction(tool_id: int, payload: ToolInstructionPayload) -> dict[str, Any]:
    result = courseware.set_tool_instruction(tool_id, payload.instruction)
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return result


# ── 培训方案：预习与正式发放 ─────────────────────────────────────

@router.post("/preview-claims")
def claim_preview(payload: ClaimPreviewPayload) -> dict[str, Any]:
    result = courseware.claim_preview(
        payload.training_plan_id, payload.apprentice_id, payload.pack_id)
    if not result["ok"]:
        raise HTTPException(status_code=409, detail=result["message"])
    return result


@router.post("/issues")
def issue_formal(payload: FormalIssuePayload) -> dict[str, Any]:
    """办理正式发放；可携带配方更正，缺件时拒绝且不产生正式发放。"""
    result = courseware.issue_formal(
        payload.training_plan_id, payload.apprentice_id,
        payload.pack_id, payload.correction_id)
    if not result["ok"]:
        raise HTTPException(status_code=409, detail=result["message"])
    return result


@router.get("/issues")
def list_issues(training_plan_id: int | None = Query(default=None)) -> dict[str, Any]:
    return courseware.list_issues(training_plan_id)


@router.get("/issues/{issue_no}")
def download_issue(issue_no: str) -> dict[str, Any]:
    """按发放编号重取首发材料与原数量。"""
    result = courseware.download_issue(issue_no)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return result


@router.post("/issues/sign")
def sign_receipt(payload: SignPayload) -> dict[str, Any]:
    result = courseware.sign_receipt(payload.issue_no)
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return result


# ── 配方更正 ─────────────────────────────────────────────────────

@router.get("/recipes")
def list_recipes() -> dict[str, Any]:
    return courseware.list_recipes()


@router.get("/corrections")
def list_corrections() -> dict[str, Any]:
    return courseware.list_corrections()


@router.post("/corrections/apply")
def apply_correction(payload: CorrectionPayload) -> dict[str, Any]:
    result = courseware.apply_correction(payload.correction_id)
    if not result["ok"]:
        raise HTTPException(status_code=409, detail=result["message"])
    return result
