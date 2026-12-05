"""当日幂等跳过 + 失败后当天重试的调度逻辑回归测试。

覆盖：
- daily 任务当天已成功则跳过自动补跑（不重复生成，不新增 run 记录）
- 手动 run-now 不受幂等跳过限制
- 失败后当天重试（受 MAX_DAILY_FAILURE_RETRIES 上限），手动触发失败不重试
"""

from datetime import timedelta

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.db.models import ScheduledTask, ScheduledTaskRun, utc_now
from app.scheduled_tasks.service import (
    MAX_DAILY_FAILURE_RETRIES,
    _already_succeeded_today,
    _should_retry_failure,
    _skip_if_already_succeeded_today,
)


def _engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    return engine


def _task(**kw):
    base = dict(
        id="sched_test",
        tenant_id="tenant",
        agent_id="agent",
        created_by_user_id="owner",
        title="每日 AI 资讯摘要",
        prompt="test",
        schedule_type="daily",
        schedule_json={"time": "08:30"},
        timezone="Asia/Shanghai",
        status="active",
        misfire_policy="coalesce",
        next_run_at=utc_now() - timedelta(hours=1),  # 已过期，模拟重启后待补跑
    )
    base.update(kw)
    return ScheduledTask(**base)


def _run(task, status, finished_at=None, run_id="schedrun_1", scheduled_for=None):
    return ScheduledTaskRun(
        id=run_id,
        tenant_id=task.tenant_id,
        scheduled_task_id=task.id,
        agent_id=task.agent_id,
        user_id=task.created_by_user_id,
        scheduled_for=scheduled_for or task.next_run_at or utc_now(),
        status=status,
        finished_at=finished_at or utc_now(),
    )


def test_already_succeeded_today():
    engine = _engine()
    with Session(engine) as db:
        task = _task()
        db.add(task)
        db.commit()
        assert _already_succeeded_today(db, task, utc_now()) is False
        db.add(_run(task, "succeeded"))
        db.commit()
        assert _already_succeeded_today(db, task, utc_now()) is True
    engine.dispose()


def test_already_succeeded_yesterday_not_today():
    engine = _engine()
    with Session(engine) as db:
        task = _task()
        db.add(task)
        db.commit()
        db.add(_run(task, "succeeded", finished_at=utc_now() - timedelta(days=1), run_id="old"))
        db.commit()
        assert _already_succeeded_today(db, task, utc_now()) is False


def test_skip_if_already_succeeded_today():
    engine = _engine()
    with Session(engine) as db:
        task = _task(next_run_at=utc_now() - timedelta(hours=1))
        db.add(task)
        db.commit()
        db.add(_run(task, "succeeded"))
        db.commit()
        skipped = _skip_if_already_succeeded_today(db, task, task.next_run_at, manual=False)
        assert skipped is not None
        assert skipped.status == "succeeded"
        db.refresh(task)
        assert task.next_run_at > utc_now()
        # 不新增 run 记录（唯一约束安全）
        count = len(
            db.exec(select(ScheduledTaskRun).where(ScheduledTaskRun.scheduled_task_id == task.id)).all()
        )
        assert count == 1
    engine.dispose()


def test_skip_not_applied_to_manual():
    engine = _engine()
    with Session(engine) as db:
        task = _task()
        db.add(task)
        db.commit()
        db.add(_run(task, "succeeded"))
        db.commit()
        assert _skip_if_already_succeeded_today(db, task, utc_now(), manual=True) is None
    engine.dispose()


def test_should_retry_failure_within_limit():
    engine = _engine()
    with Session(engine) as db:
        task = _task()
        db.add(task)
        db.commit()
        current = _run(task, "failed", run_id="current")
        db.add(current)
        db.commit()
        assert _should_retry_failure(db, task, current, manual=False) is True
        for i in range(MAX_DAILY_FAILURE_RETRIES):
            prev = _run(task, "failed", run_id=f"prev_{i}")
            prev.scheduled_for = utc_now() + timedelta(minutes=5 * (i + 1))
            db.add(prev)
        db.commit()
        assert _should_retry_failure(db, task, current, manual=False) is False
    engine.dispose()


def test_should_retry_failure_not_for_manual():
    engine = _engine()
    with Session(engine) as db:
        task = _task()
        db.add(task)
        db.commit()
        current = _run(task, "failed", run_id="current")
        db.add(current)
        db.commit()
        assert _should_retry_failure(db, task, current, manual=True) is False
    engine.dispose()
