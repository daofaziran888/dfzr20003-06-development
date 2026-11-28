"""工序教材包测试：走通「图谱送出教材 → 培训方案预习 → 正式发放」全链路。

重点验证四类约束：
1. 教材包的工序与用料必须来自同一份可用配方；
2. 预习只要求工序确认，缺必需工具说明/原料时不能正式发放，且预习稿要标出缺项；
3. 同一发放编号重复下载拿到首发材料与原数量；
4. 配方更正与正式发放同办时，正式稿用更正后的蓝靛用量并生成备料调整回执。
"""
from __future__ import annotations

import pytest

from app.services import courseware
from app.store import store

BLUE_CALICO_SKILL = 4
BLUE_CALICO_PLAN = 4
BLUE_CALICO_APPRENTICE = 4
BLUE_INDIGO_ID = 4


@pytest.fixture(autouse=True)
def _reset_internal_tables():
    courseware._reset_for_tests()
    yield
    courseware._reset_for_tests()


def _issue_material(issue: dict, material_id: int) -> dict:
    return next(
        item for item in issue["用料快照"] if int(item["原料ID"]) == material_id
    )


class TestSendAndPreview:
    def test_send_preview_from_confirmed_skill(self):
        result = courseware.send_courseware(BLUE_CALICO_SKILL, courseware.PREVIEW)
        assert result["ok"] is True
        pack = result["pack"]
        assert pack["类型"] == courseware.PREVIEW
        assert pack["工序已确认"] is True
        assert pack["可预习"] is True
        # 染缸缺工具说明，预习稿要能明确看出来，且不得标记可正式发放。
        assert pack["可正式发放"] is False
        assert pack["工具说明齐全"] is False
        assert any("染缸" in item for item in pack["缺项"])

    def test_unconfirmed_skill_cannot_send(self):
        result = courseware.send_courseware(1, courseware.PREVIEW)
        assert result["ok"] is False
        assert "尚未确认" in result["message"]

    def test_required_material_missing_still_previewable(self):
        # 去掉石灰的实际用料，预习仍可领取，但正式发放必须拒绝。
        recipe = store.internal_find("recipes", "id", 1)
        for item in recipe["用料"]:
            if int(item["原料ID"]) == 5:
                item["用量"] = None
        result = courseware.send_courseware(BLUE_CALICO_SKILL, courseware.PREVIEW)
        pack = result["pack"]
        assert pack["可预习"] is True
        assert pack["可正式发放"] is False
        assert any("石灰" in item for item in pack["缺项"])

    def test_claim_preview_snapshots_quantity(self):
        pack = courseware.send_courseware(BLUE_CALICO_SKILL)["pack"]
        result = courseware.claim_preview(
            BLUE_CALICO_PLAN, BLUE_CALICO_APPRENTICE, pack["id"])
        assert result["ok"] is True
        issue = result["issue"]
        assert issue["发放编号"].startswith("FF-BLF-YX-")
        assert _issue_material(issue, BLUE_INDIGO_ID)["用量"] == 3


class TestPackValidation:
    def test_download_requires_same_recipe(self):
        pack = courseware.send_courseware(BLUE_CALICO_SKILL)["pack"]
        assert courseware.download_pack(pack["id"])["ok"] is True

        # 篡改用量，破坏“工序与用料同源”，下载必须被拒。
        pack["用料"][0]["用量"] = 99
        result = courseware.download_pack(pack["id"])
        assert result["ok"] is False
        assert "用量" in result["message"]

    def test_material_from_other_recipe_rejected(self):
        pack = courseware.send_courseware(BLUE_CALICO_SKILL)["pack"]
        pack["用料"].append({
            "原料ID": 1, "原料名称": "其他技艺原料",
            "用量": 1, "单位": "千克", "必需": True,
        })
        result = courseware.download_pack(pack["id"])
        assert result["ok"] is False
        assert "不属于本配方" in result["message"]

    def test_disabled_recipe_rejected(self):
        pack = courseware.send_courseware(BLUE_CALICO_SKILL)["pack"]
        recipe = store.internal_find("recipes", "id", int(pack["配方ID"]))
        recipe["状态"] = "停用"
        result = courseware.download_pack(pack["id"])
        assert result["ok"] is False
        assert "不可用" in result["message"]


class TestFormalIssueFlow:
    def test_trial_with_missing_tool_then_formal_with_correction(self):
        pack = courseware.send_courseware(BLUE_CALICO_SKILL)["pack"]
        preview = courseware.claim_preview(
            BLUE_CALICO_PLAN, BLUE_CALICO_APPRENTICE, pack["id"])["issue"]

        # 第一次试办：工具说明缺失，正式发放被拒，且不消耗配方更正。
        trial = courseware.issue_formal(
            BLUE_CALICO_PLAN, BLUE_CALICO_APPRENTICE, pack["id"], correction_id=1)
        assert trial["ok"] is False
        assert "染缸" in trial["message"]
        correction = store.internal_find("recipe_corrections", "id", 1)
        assert correction["状态"] == "待处理"
        assert not any(i["类型"] == courseware.FORMAL_ISSUE
                       for i in store.internal_rows("issues"))

        # 用完整材料 + 更正请求同时办理。
        courseware.set_tool_instruction(4, "染缸使用前浸泡清洗，避免油污影响染色。")
        result = courseware.issue_formal(
            BLUE_CALICO_PLAN, BLUE_CALICO_APPRENTICE, pack["id"], correction_id=1)
        assert result["ok"] is True
        issue = result["issue"]
        assert issue["发放编号"].startswith("FF-BLF-FS-")
        assert issue["配方版本"] == "V2"
        assert _issue_material(issue, BLUE_INDIGO_ID)["用量"] == 2

        # 学徒收到调整回执：蓝靛 3 升降到 2 升，需回收 1 升。
        assert issue["调整清单"], "领过预习稿的学徒应收到备料调整回执"
        adjustment = issue["调整清单"][0]
        assert adjustment["原料名称"] == "蓝靛"
        assert adjustment["原用量"] == 3
        assert adjustment["新用量"] == 2
        assert adjustment["需回收量"] == 1
        assert "交回 1升" in issue["回执提示"]

        # 原发放号重取首次用量：正式发放是 2 升。
        redownload = courseware.download_issue(issue["发放编号"])
        assert redownload["ok"] is True
        assert _issue_material(redownload["issue"], BLUE_INDIGO_ID)["用量"] == 2

        # 预习发放号仍取回最初 3 升，不随配方更正变化。
        preview_download = courseware.download_issue(preview["发放编号"])
        assert _issue_material(preview_download["issue"], BLUE_INDIGO_ID)["用量"] == 3

    def test_formal_without_preview_has_no_adjustment(self):
        pack = courseware.send_courseware(BLUE_CALICO_SKILL)["pack"]
        courseware.set_tool_instruction(4, "染缸说明。")
        result = courseware.issue_formal(
            BLUE_CALICO_PLAN, BLUE_CALICO_APPRENTICE, pack["id"])
        assert result["ok"] is True
        assert result["issue"]["调整清单"] == []
        assert result["issue"]["回执提示"] == ""
        assert _issue_material(result["issue"], BLUE_INDIGO_ID)["用量"] == 3

    def test_formal_issue_reuses_issue_for_same_version(self):
        pack = courseware.send_courseware(BLUE_CALICO_SKILL)["pack"]
        courseware.set_tool_instruction(4, "染缸说明。")
        first = courseware.issue_formal(
            BLUE_CALICO_PLAN, BLUE_CALICO_APPRENTICE, pack["id"])
        second = courseware.issue_formal(
            BLUE_CALICO_PLAN, BLUE_CALICO_APPRENTICE, pack["id"])
        assert second["ok"] is True
        assert second.get("reused") is True
        assert second["issue"]["发放编号"] == first["issue"]["发放编号"]
        formal_count = sum(1 for i in store.internal_rows("issues")
                           if i["类型"] == courseware.FORMAL_ISSUE)
        assert formal_count == 1

    def test_receipt_sign(self):
        pack = courseware.send_courseware(BLUE_CALICO_SKILL)["pack"]
        courseware.set_tool_instruction(4, "染缸说明。")
        issue = courseware.issue_formal(
            BLUE_CALICO_PLAN, BLUE_CALICO_APPRENTICE, pack["id"])["issue"]
        assert issue["状态"] == "已受理"
        signed = courseware.sign_receipt(issue["发放编号"])
        assert signed["ok"] is True
        assert signed["issue"]["状态"] == "已签回执"


class TestCorrectionGuards:
    def test_correction_requires_checks(self):
        correction = store.internal_find("recipe_corrections", "id", 1)
        correction["库房可回收"] = False
        result = courseware.apply_correction(1)
        assert result["ok"] is False
        assert "库房" in result["message"]

    def test_correction_creates_new_current_version(self):
        result = courseware.apply_correction(1)
        assert result["ok"] is True
        new_recipe = result["recipe"]
        assert new_recipe["版本"] == "V2"
        assert new_recipe["是否当前"] is True
        old = store.internal_find("recipes", "id", 1)
        assert old["是否当前"] is False
        blue = next(i for i in new_recipe["用料"] if int(i["原料ID"]) == BLUE_INDIGO_ID)
        assert blue["用量"] == 2
