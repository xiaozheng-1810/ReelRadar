from __future__ import annotations

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import Condition, CrawlJob, CrawlSnapshot
from app.services.filters import condition_fingerprint, default_schema, filter_summary, normalize_filters


def _filters(**overrides):
    data = {
        "keyword": "  冰箱  补贴  ",
        "search_type": " 按综合搜 ",
        "hot_tags": [" 潜力素材 ", "新发素材", "潜力素材"],
        "category": " 食品饮料 ",
        "material_form": " 商品展示 ",
        "account_types": ["达人号", "品牌自营号"],
        "date_range": " 近7天 ",
        "sort": " 跑量分 ",
        "popover_filters": {
            "跑量分": " >80 ",
            "脚本内容": ["用户痛点", "适用场景", "用户痛点"],
            "设备": "不限",
        },
        "受众画像": {"gender": "女性居多"},
    }
    data.update(overrides)
    return data


def test_normalize_filters_is_canonical_idempotent_and_keeps_extra_filters():
    raw = _filters()
    normalized = normalize_filters(raw)
    assert normalized["keyword"] == "冰箱 补贴"
    assert normalized["category"] == "食品饮料"
    assert normalized["hot_tags"] == ["新发素材", "潜力素材"]
    assert normalized["account_types"] == ["品牌自营号", "达人号"]
    assert normalized["sort"] == {"field": "跑量分"}
    assert normalized["popover_filters"] == [
        {"label": "脚本内容", "values": ["用户痛点", "适用场景"]},
        {"label": "设备", "values": ["不限"]},
        {"label": "跑量分", "values": [">80"]},
    ]
    assert normalized["extra_filters"] == {"受众画像": {"gender": "女性居多"}}
    assert normalize_filters(normalized) == normalized
    assert normalize_filters({"sort": {"field": " 跑量分 ", "sub": "  "}}) == {"sort": {"field": "跑量分"}}
    assert normalize_filters({"hot_tags": "新发素材", "unknown": "x"})["extra_filters"] == {"unknown": "x"}


def test_fingerprint_is_stable_for_equivalent_filters_and_changes_for_different_conditions():
    first = _filters()
    second = _filters(
        keyword="冰箱 补贴",
        hot_tags=["新发素材", "潜力素材"],
        category="食品饮料",
        sort={"field": "跑量分"},
        popover_filters=[
            {"label": "设备", "values": ["不限"]},
            {"label": "跑量分", "values": [">80"]},
            {"label": "脚本内容", "values": ["用户痛点", "适用场景"]},
        ],
    )
    assert normalize_filters(first) == normalize_filters(second)
    assert condition_fingerprint(first) == condition_fingerprint(second)
    assert len(condition_fingerprint(first)) == 64
    assert condition_fingerprint(_filters(category="美妆护肤")) != condition_fingerprint(first)
    assert condition_fingerprint(_filters(sort="投放天数")) != condition_fingerprint(first)
    assert condition_fingerprint(_filters(popover_filters={"跑量分": ">90"})) != condition_fingerprint(first)


def test_filter_summary_uses_chinese_labels_and_includes_unsupported_marker():
    summary = filter_summary(_filters())
    by_label = {item["label"]: item["value"] for item in summary}
    assert by_label["品类"] == "食品饮料"
    assert by_label["热门筛选"] == "新发素材、潜力素材"
    assert by_label["时间范围"] == "近7天"
    assert "排序" in by_label and "待适配条件" in by_label
    assert "脚本内容" in by_label and "受众画像" in by_label["待适配条件"]


def test_default_schema_contains_confirmed_filters_and_unsupported_list():
    schema = default_schema()
    assert schema["source"] == "seed"
    assert schema["category"]["label"] == "品类筛选"
    assert "食品饮料" in schema["category"]["options"]
    assert schema["date_range"]["options"] == ["近1小时", "近6小时", "今天", "昨天", "近7天", "近30天", "近90天"]
    assert [item["field"] for item in schema["sort"]["options"]] == ["投放时间", "投放天数", "跑量分", "预估播放量", "完播率", "点赞数", "其他"]
    unsupported = {item["label"]: item["reason"] for item in schema["unsupported"]}
    assert {"受众画像", "广告属性", "素材属性", "发现城市", "直播筛选"} <= set(unsupported)
    assert all(unsupported.values())
    assert any(item["label"] == "跑量分" and item["supported"] for item in schema["popover_filters"])


def test_create_condition_conflict_soft_delete_and_reuse(registered_client):
    filters = {"category": "宠物用品", "hot_tags": ["新发素材"]}
    created = registered_client.post("/api/conditions", json={"name": "宠物用品", "filters": filters})
    assert created.status_code == 200, created.text
    condition_id = created.json()["condition"]["id"]
    conflict = registered_client.post("/api/conditions", json={"name": "重复", "filters": filters})
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["existing_id"] == condition_id
    assert "宠物用品" in conflict.json()["detail"]["message"]

    assert registered_client.delete(f"/api/conditions/{condition_id}").status_code == 200
    recreated = registered_client.post("/api/conditions", json={"name": "重建宠物用品", "filters": filters})
    assert recreated.status_code == 200
    assert recreated.json()["condition"]["id"] != condition_id


def test_condition_crud_detail_summary_rename_and_delete(registered_client):
    created = registered_client.post(
        "/api/conditions",
        json={"name": "食品条件", "filters": {"category": "食品饮料", "popover_filters": [{"label": "跑量分", "values": [">80"]}]}},
    )
    assert created.status_code == 200
    cid = created.json()["condition"]["id"]
    detail = registered_client.get(f"/api/conditions/{cid}")
    assert detail.status_code == 200
    payload = detail.json()["condition"]
    assert payload["name"] == "食品条件"
    assert any(item["label"] == "品类" and item["value"] == "食品饮料" for item in payload["filter_summary"])
    assert any(item["key"] == "popover:跑量分" for item in payload["filter_summary"])

    renamed = registered_client.put(
        f"/api/conditions/{cid}",
        json={"name": "食品条件-改名", "filters": {"category": "食品饮料", "popover_filters": [{"label": "跑量分", "values": [">80"]}]}},
    )
    assert renamed.status_code == 200
    assert renamed.json()["condition"]["name"] == "食品条件-改名"

    good_rename = registered_client.put(
        f"/api/conditions/{cid}",
        json={"name": "食品条件-最终名", "filters": {"category": "食品饮料", "popover_filters": [{"label": "跑量分", "values": [">80"]}]}},
    )
    assert good_rename.status_code == 200
    assert good_rename.json()["condition"]["name"] == "食品条件-最终名"
    assert registered_client.get("/api/conditions").json()["items"][0]["name"] == "食品条件-最终名"

    deleted = registered_client.delete(f"/api/conditions/{cid}")
    assert deleted.status_code == 200
    assert registered_client.get(f"/api/conditions/{cid}").status_code == 404
    assert registered_client.get("/api/conditions").json()["items"] == []


def test_condition_update_cannot_change_filters_after_snapshot_history(registered_client, db_session):
    created = registered_client.post("/api/conditions", json={"name": "历史条件", "filters": {"category": "食品饮料"}})
    assert created.status_code == 200
    condition_id = created.json()["condition"]["id"]
    job = CrawlJob(condition_id=condition_id, trigger="manual", status="success", stage="完成")
    db_session.add(job)
    db_session.flush()
    db_session.add(CrawlSnapshot(job_id=job.id, condition_id=condition_id, total_results=10, status="success", summary={}))
    db_session.commit()

    changed = registered_client.put(
        f"/api/conditions/{condition_id}",
        json={"name": "历史条件", "filters": {"category": "美妆护肤"}},
    )
    assert changed.status_code == 409
    assert "抓取历史" in changed.json()["detail"]

    renamed = registered_client.put(
        f"/api/conditions/{condition_id}",
        json={"name": "历史条件-仅改名", "filters": {"category": "食品饮料"}},
    )
    assert renamed.status_code == 200
    assert renamed.json()["condition"]["name"] == "历史条件-仅改名"


def test_condition_update_to_duplicate_fingerprint_returns_conflict(registered_client):
    first = registered_client.post("/api/conditions", json={"name": "条件A", "filters": {"category": "食品饮料"}})
    second = registered_client.post("/api/conditions", json={"name": "条件B", "filters": {"category": "美妆护肤"}})
    assert first.status_code == second.status_code == 200
    duplicate = registered_client.put(
        f"/api/conditions/{second.json()['condition']['id']}",
        json={"name": "条件B", "filters": {"category": "食品饮料"}},
    )
    assert duplicate.status_code == 409
    assert "食品饮料" in duplicate.json()["detail"] or "相同筛选条件" in duplicate.json()["detail"]


def test_database_partial_unique_index_blocks_duplicate_active_conditions(db_session):
    first = Condition(name="A", filters={}, fingerprint="same-fingerprint", owner_id=None)
    db_session.add(first)
    db_session.commit()
    duplicate = Condition(name="B", filters={}, fingerprint="same-fingerprint", owner_id=None)
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    from app.utils import utcnow

    first = db_session.scalar(select(Condition).where(Condition.id == first.id))
    first.deleted_at = utcnow()
    db_session.commit()
    db_session.add(Condition(name="C", filters={}, fingerprint="same-fingerprint", owner_id=None))
    db_session.commit()
    assert db_session.scalar(select(func.count(Condition.id))) == 2
