from __future__ import annotations

import copy
import re
from typing import Any

from ..utils import canonical_json, sha256_text, utcnow, iso_utc

SEARCH_TYPES = ["按综合搜", "按达人搜", "按标题搜", "按直播搜", "按口播文案搜"]
HOT_TAGS = ["新发素材", "潜力素材", "团队追踪账号", "品牌自营号"]
CATEGORIES = [
    "全部", "综合", "服饰内衣", "鞋靴箱包", "食品饮料", "美妆护肤", "运动户外", "日用百货",
    "家居家纺", "母婴用品", "医药保健", "3C数码", "厨卫家电", "家具建材", "珠宝饰品", "玩具乐器",
    "图书教育", "礼品文创", "生鲜蔬果", "鲜花绿植", "宠物用品", "汽配摩托", "钟表配饰",
    "本地生活", "二手商品", "奢侈品", "原料包装", "其他",
]
MATERIAL_FORMS = ["全部", "商品展示", "单人出镜", "多人演绎", "AI创作"]
ACCOUNT_TYPES = ["品牌自营号", "商家自营号", "达人号"]
DATE_RANGES = ["近1小时", "近6小时", "今天", "昨天", "近7天", "近30天", "近90天"]
SORT_OPTIONS = [
    {"field": "投放时间", "subs": []},
    {"field": "投放天数", "subs": []},
    {"field": "跑量分", "subs": []},
    {"field": "预估播放量", "subs": ["近3日预估播放量", "预估总播放量"]},
    {"field": "完播率", "subs": ["5秒完播率", "完播率"]},
    {"field": "点赞数", "subs": []},
    {"field": "其他", "subs": ["关联直播引流创意数", "关联直播场次", "评论数", "收藏数"]},
]
COMPLETION_OPTIONS = ["全部", "<5%", "5%-10%", "10%-15%", "15%-20%", "20%-25%", ">25%"]
SCORE_OPTIONS = ["不限", ">80", "60-80", "50-60", "30-50", "<30"]
LIKE_OPTIONS = ["不限", "<1万", "1-5万", "5-10万", "10-50万", "50-100万", "100-200万", ">200万"]
SCRIPT_OPTIONS = [
    "全部", "适用人群", "适用场景", "节日营销", "营销活动", "用户痛点", "产品介绍",
    "营销卖点", "产品功效", "引导下单", "氛围烘托", "物流介绍",
]
DEVICE_OPTIONS = ["不限", "iOS", "Android"]
RATIO_OPTIONS = ["不限", "横版", "竖版", "方形"]
DURATION_OPTIONS = ["不限", "≤15S", "16S~30S", "31S~60S", "≥61S"]
LIVE_VIEW_OPTIONS = ["不限", "<1w", "1-5w", "5-10w", "10-50w", "50-100w", "100-300w", ">300w"]
LIVE_PRICE_OPTIONS = ["不限", "<10元", "10-50元", "50-100元", "500-1000元", ">1000元"]
PROVINCES = [
    "北京市", "天津市", "河北省", "山西省", "内蒙古自治区", "辽宁省", "吉林省", "黑龙江省",
    "上海市", "江苏省", "浙江省", "安徽省", "福建省", "江西省", "山东省", "河南省", "湖北省",
    "湖南省", "广东省", "广西壮族自治区", "海南省", "重庆市", "四川省", "贵州省", "云南省",
    "西藏自治区", "陕西省", "甘肃省", "青海省", "宁夏回族自治区", "新疆维吾尔自治区",
    "台湾省", "香港特别行政区", "澳门特别行政区",
]

POPOVER_FILTERS = [
    {"label": "5秒完播率", "type": "single", "options": COMPLETION_OPTIONS, "supported": True},
    {"label": "完播率", "type": "single", "options": COMPLETION_OPTIONS, "supported": True},
    {"label": "跑量分", "type": "single", "options": SCORE_OPTIONS, "supported": True},
    {"label": "跑量趋势", "type": "single", "options": ["不限", "快速上升", "稳定跑量"], "supported": True},
    {"label": "点赞数", "type": "single", "options": LIKE_OPTIONS, "supported": True},
    {"label": "脚本内容", "type": "multi", "options": SCRIPT_OPTIONS, "supported": True},
    {"label": "设备", "type": "multi", "options": DEVICE_OPTIONS, "supported": True},
    {"label": "素材比例", "type": "single", "options": RATIO_OPTIONS, "supported": True},
    {"label": "素材时长", "type": "single", "options": DURATION_OPTIONS, "supported": True},
    {"label": "直播平均场观", "type": "single", "options": LIVE_VIEW_OPTIONS, "supported": True},
    {"label": "直播客单价", "type": "single", "options": LIVE_PRICE_OPTIONS, "supported": True},
    {"label": "发现城市", "type": "double-select", "options": PROVINCES, "supported": False, "reason": "二级城市联动待适配，当前不会静默忽略"},
    {"label": "受众画像", "type": "complex", "options": [], "supported": False, "reason": "性别、年龄、地区组合画像待人工确认"},
    {"label": "广告属性", "type": "complex", "options": [], "supported": False, "reason": "页面未提供稳定可选项"},
    {"label": "素材属性", "type": "complex", "options": [], "supported": False, "reason": "页面未提供稳定可选项"},
    {"label": "直播筛选", "type": "complex", "options": [], "supported": False, "reason": "页面未提供稳定可选项"},
]


def default_schema() -> dict[str, Any]:
    return {
        "source": "seed",
        "source_url": "https://cy.chanmama.com/case/liveDrainageSearch/",
        "version": "2026.12-seed",
        "detected_at": None,
        "keyword": {"key": "keyword", "label": "搜索关键词", "type": "text", "placeholder": "请输入广告/达人/直播/口播文案关键词"},
        "search_type": {"key": "search_type", "label": "搜索方式", "type": "single", "options": SEARCH_TYPES},
        "hot_tags": {"key": "hot_tags", "label": "热门筛选", "type": "multi", "options": HOT_TAGS},
        "category": {"key": "category", "label": "品类筛选", "type": "single", "options": CATEGORIES},
        "material_form": {"key": "material_form", "label": "素材形式", "type": "single", "options": MATERIAL_FORMS},
        "account_types": {"key": "account_types", "label": "抖音号类型", "type": "multi", "options": ACCOUNT_TYPES},
        "date_range": {"key": "date_range", "label": "时间范围", "type": "single", "options": DATE_RANGES},
        "sort": {"key": "sort", "label": "排序", "type": "sort", "options": SORT_OPTIONS},
        "popover_filters": POPOVER_FILTERS,
        "unsupported": [
            {"label": item["label"], "reason": item.get("reason", "当前未适配")}
            for item in POPOVER_FILTERS if not item.get("supported", True)
        ],
        "notes": [
            "结构感知会从目标页实时读取当前筛选区文案、选项、排序项和更多筛选控件。",
            "页面存在加密接口，本项目不破解签名，使用已登录浏览器真实交互并读取页面渲染结果。",
            "待适配筛选项会在界面明确提示，不会被静默忽略。",
        ],
    }


def schema_with_probe(base: dict[str, Any], probe: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for key in ("search_types", "hot_tags", "categories", "material_forms", "account_types", "date_ranges"):
        if probe.get(key):
            mapped = {
                "search_types": "search_type",
                "hot_tags": "hot_tags",
                "categories": "category",
                "material_forms": "material_form",
                "account_types": "account_types",
                "date_ranges": "date_range",
            }[key]
            target = merged.get(mapped, {})
            # Live probing can miss a lazily rendered option (for example AI创作
            # inside the material-form control). Preserve the confirmed seed
            # options and append newly discovered live options.
            target["options"] = list(dict.fromkeys(list(probe[key]) + list(target.get("options", []))))
            merged[mapped] = target
    if probe.get("sort_options"):
        live_by_field = {item.get("field"): item for item in probe["sort_options"] if item.get("field")}
        merged_sort = []
        for seed_item in merged.get("sort", {}).get("options", []):
            field = seed_item.get("field")
            merged_sort.append(live_by_field.pop(field, seed_item) if field in live_by_field else seed_item)
        merged_sort.extend(live_by_field.values())
        merged["sort"]["options"] = merged_sort
    if probe.get("popover_filters"):
        by_label = {item["label"]: item for item in probe["popover_filters"]}
        changed = []
        for seed_item in merged.get("popover_filters", []):
            live = by_label.get(seed_item["label"])
            if not live:
                changed.append(seed_item)
                continue
            item = copy.deepcopy(seed_item)
            if live.get("options"):
                item["options"] = live["options"]
            if live.get("supported") is not None:
                item["supported"] = bool(live["supported"])
            if live.get("reason"):
                item["reason"] = live["reason"]
            changed.append(item)
        for label, live in by_label.items():
            if not any(item["label"] == label for item in changed):
                changed.append(live)
        merged["popover_filters"] = changed
    merged["unsupported"] = [
        {"label": item["label"], "reason": item.get("reason", "当前未适配")}
        for item in merged.get("popover_filters", []) if not item.get("supported", True)
    ]
    merged["source"] = "live_probe"
    merged["version"] = probe.get("version") or utcnow().strftime("%Y.%m.%d-%H%M")
    merged["detected_at"] = iso_utc(utcnow())
    return merged


def normalize_filters(raw: dict[str, Any] | None) -> dict[str, Any]:
    raw = raw or {}
    result: dict[str, Any] = {}

    def clean_text(value: Any) -> str:
        return re.sub(r"\s+", " ", str(value)).strip()

    text_keys = ["keyword", "search_type", "category", "material_form", "date_range"]
    for key in text_keys:
        value = raw.get(key)
        if value is not None and clean_text(value):
            result[key] = clean_text(value)

    list_keys = ["hot_tags", "account_types"]
    for key in list_keys:
        value = raw.get(key)
        if isinstance(value, (str, int, float, bool)):
            value = [value]
        if isinstance(value, (list, tuple, set)):
            cleaned = sorted({clean_text(item) for item in value if clean_text(item)})
            if cleaned:
                result[key] = cleaned

    sort = raw.get("sort")
    if isinstance(sort, str) and clean_text(sort):
        result["sort"] = {"field": clean_text(sort)}
    elif isinstance(sort, dict) and clean_text(sort.get("field", "")):
        item = {"field": clean_text(sort["field"])}
        sub = clean_text(sort.get("sub", ""))
        if sub:
            item["sub"] = sub
        result["sort"] = item

    popovers = raw.get("popover_filters")
    if isinstance(popovers, dict):
        popovers = [{"label": label, "values": value} for label, value in popovers.items()]
    if isinstance(popovers, (list, tuple)):
        cleaned_popovers: list[dict[str, Any]] = []
        for item in popovers:
            if not isinstance(item, dict):
                continue
            label = clean_text(item.get("label", ""))
            values = item.get("values", item.get("value", []))
            if values is None:
                continue
            if isinstance(values, (str, int, float, bool)):
                values = [values]
            if not isinstance(values, (list, tuple, set)):
                continue
            cleaned_values = sorted({clean_text(value) for value in values if clean_text(value)})
            if label and cleaned_values:
                cleaned_popovers.append({"label": label, "values": cleaned_values})
        if cleaned_popovers:
            cleaned_popovers.sort(key=lambda item: item["label"])
            result["popover_filters"] = cleaned_popovers

    # Preserve explicitly supplied unknown keys only for display/fingerprint, but mark them
    # so the crawler can reject them rather than silently ignoring a user's condition.
    known = set(text_keys + list_keys + ["sort", "popover_filters"])
    extras: dict[str, Any] = {}
    if isinstance(raw.get("extra_filters"), dict):
        extras.update(raw["extra_filters"])
    for key, value in raw.items():
        if key == "extra_filters" or key in known:
            continue
        if value not in (None, "", [], {}):
            extras[str(key)] = value
    if extras:
        result["extra_filters"] = extras
    return result


def condition_fingerprint(filters: dict[str, Any]) -> str:
    normalized = normalize_filters(filters)
    return sha256_text(canonical_json(normalized))


def filter_summary(filters: dict[str, Any]) -> list[dict[str, str]]:
    normalized = normalize_filters(filters)
    summary: list[dict[str, str]] = []
    labels = {
        "keyword": "关键词",
        "search_type": "搜索方式",
        "hot_tags": "热门筛选",
        "category": "品类",
        "material_form": "素材形式",
        "account_types": "账号类型",
        "date_range": "时间范围",
    }
    for key, label in labels.items():
        value = normalized.get(key)
        if value:
            summary.append({"key": key, "label": label, "value": "、".join(value) if isinstance(value, list) else str(value)})
    sort = normalized.get("sort")
    if sort:
        summary.append({"key": "sort", "label": "排序", "value": " / ".join(part for part in [sort.get("field", ""), sort.get("sub", "")] if part)})
    for item in normalized.get("popover_filters", []):
        summary.append({"key": f"popover:{item['label']}", "label": item["label"], "value": "、".join(item["values"])})
    if normalized.get("extra_filters"):
        summary.append({"key": "extra_filters", "label": "待适配条件", "value": "、".join(normalized["extra_filters"].keys())})
    return summary
