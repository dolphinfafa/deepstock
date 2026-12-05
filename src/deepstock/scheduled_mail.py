"""Private, durable aggregate receipts for authorized scheduled-task emails."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
import math
from pathlib import Path
import sqlite3
from typing import Literal
from zoneinfo import ZoneInfo

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, field_validator, model_validator

TASKS = {
    'auction-collect': 'Auction announcement collection',
    'auction-signal': 'Official auction signal',
    'auction-fill': 'Auction entry records',
    'auction-settle': 'Next-day auction settlement',
    'auction-settle-counterfactual': 'Counterfactual auction settlement',
    'auction-report': 'Auction daily report',
    'auction-minute-backfill': 'Auction historical minute backfill',
    'app-ingest': 'Research status import',
    'database-backup': 'Database backup',
    'defensive-observation': 'Scheduled Defensive ETF observation',
    'adx-shadow': 'Full ADX routing forward comparison',
    'granville-shadow': 'US Granville shadow observation',
}
HIGH_FREQUENCY = {'auction-collect', 'app-ingest'}
STAT_LABELS = {
    'completed_cohorts': 'Completed cohorts', 'cumulative_return': 'Cumulative return',
    'mean_daily_return': 'Mean daily return', 'daily_win_rate': 'Daily win rate', 'daily_t_stat': 'Daily return t-statistic',
    'completed_windows': 'Dates backfilled', 'remaining_windows': 'Missing dates',
    'frozen_report_ready': 'Complete frozen report ready', 'pending': 'Pending entries', 'filled': 'Entries filled',
    'closed': 'Settlements', 'still_open': 'Still open', 'missing_price': 'Missing quotes',
    'missed_capacity': 'Blocked by capacity', 'blocked_observations': 'Blocked observations',
    'quote_response_rows': 'Latest quote response rows', 'quote_stable_symbols': 'New stable 09:31 quotes',
    'actionable': 'Actionable signals', 'health_passed': 'Health check passed',
    'bytes': 'Backup bytes', 'integrity_ok': 'Backup integrity verified',
    'rows_received': 'Rows received', 'rows_inserted': 'Rows inserted',
    'shadow_sessions': 'Settled forward sessions', 'coverage_failures': 'Input failures',
    'identity_pending': 'Announcement identities pending verification', 'identity_recovered': 'Identities recovered this run',
    'no_progress': 'No backfill progress this run',
}
TaskId = Literal['auction-collect', 'auction-signal', 'auction-fill', 'auction-settle',
                 'auction-settle-counterfactual', 'auction-report', 'auction-minute-backfill',
                 'app-ingest', 'database-backup', 'defensive-observation', 'adx-shadow', 'granville-shadow']


class TaskResult(BaseModel):
    model_config = ConfigDict(extra='forbid')
    event_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    task_id: TaskId
    node: Literal['server', 'quant']
    started_at: AwareDatetime
    finished_at: AwareDatetime
    exit_code: StrictInt = Field(ge=-(2**31), le=2**32 - 1)
    status: Literal['completed', 'failed', 'blocked', 'skipped']
    reason: Literal['completed', 'process_failed', 'waiting_for_quota', 'waiting_for_provider_quota',
                    'fetch_failed', 'finalize_failed', 'missed_decision_cutoff', 'skipped_locked',
                    'skipped_non_trading_day', 'already_recorded', 'nothing_pending', 'result_unavailable',
                    'input_blocked', 'settlement_blocked', 'source_unavailable']
    data_date: date | None = None
    stats: dict[str, StrictInt | StrictFloat | StrictBool | None] = Field(default_factory=dict)

    @field_validator('stats')
    @classmethod
    def aggregate_only(cls, values):
        if set(values).difference(STAT_LABELS) or any(
            isinstance(v, float) and not math.isfinite(v) for v in values.values()
        ):
            raise ValueError('Only finite approved aggregate statistics are accepted')
        return values

    @model_validator(mode='after')
    def consistent(self):
        if self.finished_at < self.started_at:
            raise ValueError('Task cannot finish before starting')
        if self.node == 'quant' and self.task_id not in ('defensive-observation','adx-shadow','granville-shadow'):
            raise ValueError('Quant node may publish only its scheduled observation')
        if self.exit_code != 0 and self.status != 'failed':
            raise ValueError('Nonzero exit must remain failed')
        return self


def outbox(root: Path):
    path = root / 'artifacts/scheduled-mail/private/outbox.sqlite3'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.parent.chmod(0o700)
    db = sqlite3.connect(path, timeout=20)
    db.row_factory = sqlite3.Row
    path.chmod(0o600)
    db.execute('''CREATE TABLE IF NOT EXISTS results
        (event_id TEXT PRIMARY KEY, payload TEXT NOT NULL, state TEXT NOT NULL)''')
    # Keep the original three-column receipt/wire format. Arrival time belongs
    # to this node's queue, not the uploading computer's clock.
    db.execute('BEGIN IMMEDIATE')
    db.execute('''CREATE TABLE IF NOT EXISTS receipt_arrivals
        (event_id TEXT PRIMARY KEY, received_at REAL NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS digest_settings
        (key TEXT PRIMARY KEY, value REAL NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS digest_batches
        (batch_id TEXT PRIMARY KEY, slot_at REAL UNIQUE NOT NULL, start_at REAL NOT NULL,
         created_at REAL NOT NULL, thread_id TEXT NOT NULL, message_id TEXT NOT NULL,
         task_label TEXT NOT NULL, final_text TEXT NOT NULL, state TEXT NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS digest_members
        (event_id TEXT NOT NULL, batch_id TEXT NOT NULL, PRIMARY KEY(batch_id, event_id))''')
    db.execute('CREATE INDEX IF NOT EXISTS results_state ON results(state)')
    db.execute('CREATE INDEX IF NOT EXISTS receipt_arrival_time ON receipt_arrivals(received_at)')
    if db.execute('PRAGMA user_version').fetchone()[0] < 1:
        db.execute('INSERT OR IGNORE INTO receipt_arrivals SELECT event_id, ? FROM results',
                   (datetime.now(timezone.utc).timestamp(),))
    if db.execute('PRAGMA user_version').fetchone()[0] < 2:
        if sum(bool(r['pk']) for r in db.execute('PRAGMA table_info(digest_members)')) == 1:
            db.execute('ALTER TABLE digest_members RENAME TO digest_members_v1')
            db.execute('''CREATE TABLE digest_members
                (event_id TEXT NOT NULL, batch_id TEXT NOT NULL, PRIMARY KEY(batch_id, event_id))''')
            db.execute('INSERT INTO digest_members SELECT * FROM digest_members_v1')
            db.execute('DROP TABLE digest_members_v1')
        db.execute('PRAGMA user_version=2')
    # During a rolling restart an older in-memory web worker can still append
    # three-column receipts. Date those missing arrivals at first observation.
    db.execute('''INSERT OR IGNORE INTO receipt_arrivals SELECT r.event_id, ? FROM results r
        WHERE r.state='pending' AND NOT EXISTS
        (SELECT 1 FROM receipt_arrivals a WHERE a.event_id=r.event_id)''',
        (datetime.now(timezone.utc).timestamp(),))
    db.commit()
    return db


def enqueue(root: Path, result: TaskResult):
    payload = json.dumps(result.model_dump(mode='json'), sort_keys=True, separators=(',', ':'))
    db = outbox(root)
    try:
        db.execute("INSERT OR IGNORE INTO results VALUES (?, ?, 'pending')", (result.event_id, payload))
        db.execute('INSERT OR IGNORE INTO receipt_arrivals VALUES (?, ?)',
                   (result.event_id, datetime.now(timezone.utc).timestamp()))
        stored = db.execute('SELECT payload FROM results WHERE event_id=?', (result.event_id,)).fetchone()[0]
        if stored != payload:
            raise ValueError('A scheduled receipt identity cannot be overwritten')
        db.commit()
    finally:
        db.close()


def publish_pending(root: Path, source, client=httpx):
    """Windows sends aggregates with its existing node token, never mail credentials."""
    if not source.node_token:
        return 0
    sent = 0
    db = outbox(root)
    try:
        for row in db.execute("SELECT * FROM results WHERE state='pending' ORDER BY rowid").fetchall():
            event = TaskResult.model_validate_json(row['payload'])
            if event.node != 'quant':
                continue
            response = client.post(f'{source.public_base_url}/api/agent/scheduled-results',
                headers={'Authorization': f'Bearer {source.node_token}'},
                json=event.model_dump(mode='json'), timeout=20)
            response.raise_for_status()
            db.execute("UPDATE results SET state='published' WHERE event_id=?", (event.event_id,))
            db.commit()
            sent += 1
    finally:
        db.close()
    return sent


def summarize(result: TaskResult):
    labels = {'completed': 'Completed', 'failed': 'Failed', 'blocked': 'Blocked', 'skipped': 'Skipped'}
    reasons = {'completed': 'Task completed', 'process_failed': 'Task failed',
        'waiting_for_quota': 'Waiting for quota', 'waiting_for_provider_quota': 'Provider quota exhausted',
        'fetch_failed': 'Backfill failed', 'finalize_failed': 'Complete report generation failed',
        'missed_decision_cutoff': 'Official signal cutoff missed', 'skipped_locked': 'Skipped because another instance is running',
        'skipped_non_trading_day': 'Non-trading day', 'already_recorded': 'Already recorded',
        'nothing_pending': 'No pending records', 'result_unavailable': 'Result summary is missing or could not be verified',
        'input_blocked': 'Research inputs are incomplete', 'settlement_blocked': 'Quotes needed to settle the prospective plan are missing',
        'source_unavailable': 'Exact 09:31 quotes are missing for one or more pending entries'}
    local = ZoneInfo('Asia/Shanghai')
    lines = [f'Task: {TASKS[result.task_id]}', f'Node: {result.node}',
             f'Status: {labels[result.status]} ({reasons[result.reason]})', f'Exit code: {result.exit_code}',
             f'Started: {result.started_at.astimezone(local).isoformat()}',
             f'Finished: {result.finished_at.astimezone(local).isoformat()}']
    if result.data_date:
        lines.append(f'Data date: {result.data_date.isoformat()}')
    for key, value in result.stats.items():
        if value is None:
            continue
        if key.endswith('return') or key == 'daily_win_rate':
            shown = f'{value:.2%}'
        elif isinstance(value, bool):
            shown = 'Yes' if value else 'No'
        else:
            shown = str(value)
        lines.append(f'{STAT_LABELS[key]}: {shown}')
    return '\n'.join(lines)


def notify_pending(db, config, sender, *, thread_id: str, scope='results', now=None, health_probe=None):
    """Claim in contact state before SMTP; crashes/ambiguous sends never replay."""
    from email.utils import make_msgid
    from deepstock.session_mail import contact_text, search_token
    if scope == 'digest':
        from deepstock.scheduled_digest import notify_digest
        return notify_digest(db, config, sender, thread_id=thread_id, now=now, health_probe=health_probe)
    if scope not in ('results', 'all'):
        raise ValueError('Invalid scheduled email scope')
    now = datetime.now(timezone.utc).timestamp() if now is None else now
    db.execute("INSERT OR IGNORE INTO settings VALUES ('scheduled_activated_at', ?)", (now,))
    db.commit()
    activation = db.execute("SELECT value FROM settings WHERE key='scheduled_activated_at'").fetchone()[0]
    sent = 0
    queue = outbox(config.root)
    try:
        for row in queue.execute("SELECT * FROM results WHERE state='pending' ORDER BY rowid").fetchall():
            result = TaskResult.model_validate_json(row['payload'])
            if result.finished_at.timestamp() < activation:
                state = 'before_activation'
            elif scope == 'results' and result.task_id in HIGH_FREQUENCY and result.status == 'completed':
                state = 'suppressed_success'
            else:
                mid = make_msgid(idstring='deepstock-scheduled', domain=config.mailbox.split('@')[-1])
                text = summarize(result)
                claim = db.execute('''INSERT OR IGNORE INTO scheduled_messages
                    VALUES (?, ?, ?, ?, ?, ?, ?)''',
                    (result.event_id, mid, thread_id, result.task_id, text, 'sending', now))
                if claim.rowcount:
                    db.execute('INSERT INTO message_tokens VALUES (?, ?)', (mid, search_token(mid)))
                    db.execute('INSERT INTO outbound_text VALUES (?, ?)',
                               (mid, contact_text({'thread_id': thread_id, 'final_text': text}, task_label=TASKS[result.task_id])))
                    db.commit()
                    try:
                        sender(config, {'thread_id': thread_id, 'final_text': text}, mid,
                               task_label=TASKS[result.task_id])
                    except Exception:
                        state = 'failed_or_ambiguous'
                    else:
                        state = 'sent'
                        sent += 1
                    db.execute('UPDATE scheduled_messages SET state=? WHERE event_id=?', (state, result.event_id))
                    db.commit()
                else:
                    db.commit()
                    state = 'previously_claimed'
            queue.execute('UPDATE results SET state=? WHERE event_id=?', (state, result.event_id))
            queue.commit()
    finally:
        queue.close()
    return sent
