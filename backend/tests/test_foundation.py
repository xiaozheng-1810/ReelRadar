from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text

import app.api_core as api_core
from app.config import load_settings, settings, validate_data_paths
from app.database import SessionLocal, engine, init_db
from app.main import app
from app.models import AppSetting, Condition, CrawlJob, FilterSchema
from app.services.crawler import TargetLoginRequired


def test_config_overrides_and_data_paths_are_valid(monkeypatch):
    validate_data_paths(settings)
    assert settings.data_dir.exists()
    assert settings.media_dir.exists()
    assert settings.incoming_dir.exists()
    assert settings.target_state_path.parent.exists()
    assert settings.database_path.parent == settings.data_dir
    assert settings.target_url.endswith('/case/liveDrainageSearch/')

    fake_chrome = settings.data_dir / 'fake-chrome.exe'
    fake_chrome.write_bytes(b'MZ-not-a-real-binary')
    monkeypatch.setenv('CMM_TARGET_URL', 'https://example.test/live')
    monkeypatch.setenv('CMM_CHROME_PATH', str(fake_chrome))
    monkeypatch.setenv('CMM_SESSION_DAYS', '3')
    monkeypatch.setenv('CMM_TOP_N', '99')
    monkeypatch.setenv('CMM_MIN_DELAY_SECONDS', '8')
    monkeypatch.setenv('CMM_MAX_DELAY_SECONDS', '4')
    monkeypatch.setenv('CMM_HOST', '127.0.0.2')
    monkeypatch.setenv('CMM_PORT', '8877')
    loaded = load_settings()
    assert loaded.target_url == 'https://example.test/live'
    assert loaded.chrome_path == str(fake_chrome)
    assert loaded.session_days == 3
    assert loaded.default_top_n == 10
    assert loaded.default_min_delay == 8
    assert loaded.default_max_delay == 8
    assert loaded.scheduler_min_interval_minutes == 15
    assert loaded.host == '127.0.0.2'
    assert loaded.port == 8877
    validate_data_paths(loaded)

    invalid = replace(settings, database_path=settings.data_dir.parent / 'outside.db')
    with pytest.raises(RuntimeError, match='不在数据目录内'):
        validate_data_paths(invalid)


def test_init_db_enables_pragmas_tables_and_active_condition_index():
    init_db()
    with engine.connect() as connection:
        assert connection.execute(text('PRAGMA journal_mode')).scalar().lower() == 'wal'
        assert connection.execute(text('PRAGMA foreign_keys')).scalar() == 1
        assert connection.execute(text('PRAGMA busy_timeout')).scalar() == 30000

    tables = set(inspect(engine).get_table_names())
    expected = {
        'users', 'session_tokens', 'conditions', 'crawl_jobs', 'crawl_logs',
        'crawl_snapshots', 'ranking_items', 'videos', 'video_files', 'metric_history',
        'scheduled_tasks', 'audit_logs', 'error_logs', 'filter_schemas', 'app_settings',
    }
    assert expected <= tables

    with engine.connect() as connection:
        index_sql = connection.execute(
            text("SELECT sql FROM sqlite_master WHERE type='index' AND name='uq_condition_active_fingerprint'")
        ).scalar()
    assert index_sql and 'deleted_at IS NULL' in index_sql


def test_startup_seeds_default_schema_and_recovers_stuck_jobs():
    db = SessionLocal()
    try:
        condition = Condition(name='恢复测试条件', filters={}, fingerprint='recovery-fingerprint', owner_id=None)
        db.add(condition)
        db.flush()
        queued = CrawlJob(condition_id=condition.id, trigger='manual', status='queued', stage='等待执行')
        running = CrawlJob(condition_id=condition.id, trigger='schedule', status='running', stage='执行中')
        successful = CrawlJob(condition_id=condition.id, trigger='manual', status='success', stage='完成')
        db.add_all([queued, running, successful])
        db.commit()
        queued_id, running_id, successful_id = queued.id, running.id, successful.id
    finally:
        db.close()

    with TestClient(app) as client:
        assert client.get('/api/health').status_code == 200

    db = SessionLocal()
    try:
        queued_row = db.get(CrawlJob, queued_id)
        running_row = db.get(CrawlJob, running_id)
        success_row = db.get(CrawlJob, successful_id)
        assert queued_row.status == 'failed' and queued_row.error_code == 'APP_RESTARTED'
        assert running_row.status == 'failed' and running_row.error_code == 'APP_RESTARTED'
        assert success_row.status == 'success'
        schemas = list(db.scalars(select(FilterSchema)).all())
        assert len(schemas) == 1
        assert schemas[0].schema['source'] == 'seed'
    finally:
        db.close()


def test_settings_endpoint_reads_updates_validates_and_audits(registered_client, db_session):
    initial = registered_client.get('/api/settings')
    assert initial.status_code == 200
    runtime = initial.json()['runtime']
    assert runtime['min_delay_seconds'] >= 5
    assert runtime['max_delay_seconds'] >= runtime['min_delay_seconds']
    assert runtime['download_video'] is True and runtime['download_cover'] is True

    updated = registered_client.put(
        '/api/settings',
        json={'min_delay_seconds': 6, 'max_delay_seconds': 15, 'download_video': False, 'download_cover': True, 'top_n': 9},
    )
    assert updated.status_code == 200, updated.text
    saved = registered_client.get('/api/settings').json()['runtime']
    assert saved['min_delay_seconds'] == 6
    assert saved['max_delay_seconds'] == 15
    assert saved['download_video'] is False
    assert saved['top_n'] == 9

    assert registered_client.put('/api/settings', json={'min_delay_seconds': 4, 'max_delay_seconds': 15, 'download_video': True, 'download_cover': True, 'top_n': 10}).status_code == 422
    assert registered_client.put('/api/settings', json={'min_delay_seconds': 10, 'max_delay_seconds': 9, 'download_video': True, 'download_cover': True, 'top_n': 10}).status_code == 422
    assert registered_client.put('/api/settings', json={'min_delay_seconds': 5, 'max_delay_seconds': 12, 'download_video': True, 'download_cover': True, 'top_n': 11}).status_code == 422

    stored = db_session.get(AppSetting, 'runtime_options')
    assert stored is not None and stored.value['min_delay_seconds'] == 6
    actions = [row['action'] for row in registered_client.get('/api/audit-logs').json()['items']]
    assert 'update_settings' in actions


def test_target_status_reports_state_file_and_credential_configuration(registered_client, monkeypatch):
    state_path = settings.target_state_path
    if state_path.exists():
        state_path.unlink()
    monkeypatch.setenv('CMM_TARGET_PHONE', 'unit-target-user')
    monkeypatch.setenv('CMM_TARGET_PASSWORD', 'unit-secret-value')

    before = registered_client.get('/api/target/status')
    assert before.status_code == 200
    assert before.json()['has_state'] is False
    assert before.json()['credentials_configured'] is True
    assert before.json()['login_window_running'] is False

    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text('{"cookies":[],"origins":[]}', encoding='utf-8')
    try:
        after = registered_client.get('/api/target/status')
        assert after.status_code == 200
        assert after.json()['has_state'] is True
        assert after.json()['status'] == 'logged_in'
    finally:
        state_path.unlink(missing_ok=True)




def test_dashboard_and_target_session_action_endpoints_smoke(registered_client, monkeypatch):
    dashboard = registered_client.get("/api/dashboard")
    assert dashboard.status_code == 200
    payload = dashboard.json()
    assert {
        "stats", "target_session", "runtime_options", "recent_jobs", "conditions",
        "latest_snapshot", "selected_condition", "schema_version",
    } <= payload.keys()

    login_calls = []
    monkeypatch.setattr(
        "app.api_core.start_interactive_login",
        lambda: (login_calls.append(True) or True, "已打开目标站点登录窗口"),
    )
    monkeypatch.setattr("app.api_core.login_running", lambda: False)
    login = registered_client.post("/api/target/login")
    assert login.status_code == 200
    assert login.json()["accepted"] is True
    assert login.json()["message"] == "已打开目标站点登录窗口"
    assert login.json()["login_window_running"] is False
    assert login_calls == [True]

    state_path = settings.target_state_path
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text('{"cookies":[],"origins":[]}', encoding="utf-8")
    cleared = registered_client.delete("/api/target/session")
    assert cleared.status_code == 200
    assert cleared.json()["ok"] is True
    assert not state_path.exists()

    actions = [item["action"] for item in registered_client.get("/api/audit-logs").json()["items"]]
    assert {"start_target_login", "clear_target_session"} <= set(actions)


def test_schema_probe_merges_live_data_and_reports_login_failure(registered_client, db_session, monkeypatch):
    def fake_probe(self):
        return {
            'search_types': ['按综合搜', '结构测试搜索'],
            'hot_tags': ['新发素材'],
            'categories': ['全部', '结构测试品类'],
            'material_forms': ['全部', '结构测试形式'],
            'account_types': ['品牌自营号'],
            'date_ranges': ['近7天', '近30天'],
            'sort_options': [{'field': '投放时间', 'subs': []}, {'field': '结构测试排序', 'subs': ['子项']}],
            'popover_filters': [
                {'label': '跑量分', 'type': 'single', 'options': ['不限', '>90'], 'supported': True},
                {'label': '广告属性', 'type': 'complex', 'options': [], 'supported': False, 'reason': '结构测试未适配'},
            ],
            'version': '2026.12-test-probe',
        }

    monkeypatch.setattr(api_core.TargetCrawler, 'probe_schema', fake_probe)
    response = registered_client.post('/api/schema/probe')
    assert response.status_code == 200, response.text
    schema = response.json()['schema']
    assert schema['source'] == 'live_probe'
    assert schema['version'] == '2026.12-test-probe'
    assert '结构测试品类' in schema['category']['options']
    assert 'AI创作' in schema['material_form']['options']
    assert any(item['field'] == '结构测试排序' for item in schema['sort']['options'])
    score_filter = next(item for item in schema['popover_filters'] if item['label'] == '跑量分')
    assert score_filter['options'] == ['不限', '>90']
    assert any(item['label'] == '广告属性' and item['reason'] == '结构测试未适配' for item in schema['unsupported'])
    assert len(list(db_session.scalars(select(FilterSchema)).all())) == 2

    actions = [row['action'] for row in registered_client.get('/api/audit-logs').json()['items']]
    assert 'probe_filter_schema' in actions

    def fail_probe(self):
        raise TargetLoginRequired('目标站点登录已失效，请重新登录')

    monkeypatch.setattr(api_core.TargetCrawler, 'probe_schema', fail_probe)
    failed = registered_client.post('/api/schema/probe')
    assert failed.status_code == 409
    assert failed.json()['detail']['code'] == 'TARGET_LOGIN_REQUIRED'
