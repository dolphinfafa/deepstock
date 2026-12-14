"""Twice-daily, durable scheduled-result digests with bounded health checks."""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, time, timedelta, timezone
from email.utils import make_msgid
import os
from uuid import uuid4
from zoneinfo import ZoneInfo

from deepstock.scheduled_mail import STAT_LABELS, TASKS, TaskResult, outbox

LOCAL = ZoneInfo('Asia/Shanghai')
_PROBE_REQUIRED = object()
SLOTS = (time(9, 50), time(20))
STATUS = {'completed': 'Completed', 'failed': 'Failed', 'blocked': 'Blocked', 'skipped': 'Skipped'}
REASONS = {
    'process_failed': 'Task failed. Check the logs for the cause.',
    'waiting_for_quota': 'Local quota guard is waiting for the next allowed request',
    'waiting_for_provider_quota': 'Provider quota exhausted',
    'fetch_failed': 'Backfill request failed. Check the logs for the cause.',
    'finalize_failed': 'Complete report generation failed',
    'missed_decision_cutoff': 'The decision cutoff passed before a prospective plan could be recorded',
    'result_unavailable': 'Result summary is missing or could not be verified',
    'input_blocked': 'Research input validation failed. Check the logs for the cause.',
    'settlement_blocked': 'Quotes needed to settle the prospective plan are missing',
    'source_unavailable': 'Exact 09:31 quotes are missing for one or more pending entries',
    'already_recorded': 'Already recorded', 'nothing_pending': 'No work needed',
    'skipped_locked': 'Another instance is running', 'skipped_non_trading_day': 'Non-trading day',
}
SECTIONS = (
    ('Announcement collection', ('auction-collect',)),
    ('Opening auction', ('auction-signal', 'auction-fill', 'auction-settle',
                  'auction-settle-counterfactual', 'auction-report')),
    ('Historical minute backfill', ('auction-minute-backfill',)),
    ('ADX', ('adx-shadow',)), ('Granville', ('granville-shadow',)),
    ('Defensive ETF', ('defensive-observation',)),
    ('System maintenance', ('app-ingest', 'database-backup')),
)
SUM_FIELDS = {'auction-collect': ('rows_inserted', 'identity_recovered'),
              'auction-fill': ('filled',), 'auction-settle': ('closed',),
              'auction-settle-counterfactual': ('closed',)}
LAST_FIELDS = {
    'auction-collect': ('identity_pending',),
    'auction-minute-backfill': ('completed_windows', 'remaining_windows', 'no_progress', 'frozen_report_ready'),
    'auction-signal': ('actionable', 'health_passed'),
    'auction-fill': ('missing_price', 'missed_capacity', 'quote_response_rows', 'quote_stable_symbols'),
    'auction-settle': ('still_open', 'blocked_observations'),
    'auction-settle-counterfactual': ('still_open', 'blocked_observations'),
    'auction-report': ('completed_cohorts', 'cumulative_return', 'mean_daily_return'),
    'adx-shadow': ('shadow_sessions', 'coverage_failures'),
    'granville-shadow': ('shadow_sessions', 'coverage_failures'),
    'database-backup': ('integrity_ok',),
}


@contextmanager
def _delivery_lock(root):
    """OS releases this lock on death; SQLite receipt writers remain independent."""
    path = root / 'artifacts/scheduled-mail/private/digest.lock'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as handle:
        if handle.seek(0, os.SEEK_END) == 0:
            handle.write(b'0')
            handle.flush()
        handle.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            if os.name == 'nt':
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def latest_slot(now):
    local = datetime.fromtimestamp(now, LOCAL)
    candidates = [datetime.combine(local.date(), t, LOCAL) for t in SLOTS]
    return max(t.timestamp() for t in candidates if t <= local) if local.time() >= SLOTS[0] else (
        datetime.combine(local.date() - timedelta(days=1), SLOTS[-1], LOCAL).timestamp())


def _effective(rows):
    # An idempotent/no-work retry cannot clear an earlier actual failure.
    return next((r for r in reversed(rows) if r.status != 'skipped'), rows[-1])


def _value(key, value):
    if key.endswith('return') or key == 'daily_win_rate':
        return f'{value:.2%}'
    if isinstance(value, bool):
        return 'Yes' if value else 'No'
    return str(value)


def _count_label(count, noun):
    return f"{count} {noun}{'' if count == 1 else 's'}"


def _task_text(rows):
    last = _effective(rows)
    counts = Counter(r.status for r in rows)
    parts = [f"{_count_label(len(rows), 'run')} (" + ', '.join(f'{STATUS[k]}: {counts[k]}' for k in STATUS if counts[k]) + ')',
             f'Latest effective status: {STATUS[last.status]}']
    anomalies = [r for r in rows if r.status in ('failed', 'blocked')]
    if anomalies:
        reasons = Counter(r.reason for r in anomalies)
        parts.append('Issues this period: ' + '. '.join(f'{REASONS.get(k, "Check the logs for the cause")} ({_count_label(v, "run")})' for k, v in sorted(reasons.items())))
        codes = sorted({r.exit_code for r in anomalies if r.exit_code})
        if codes:
            parts.append('Failure exit codes: ' + ', '.join(map(str, codes)))
        if last.status == 'completed':
            parts.append('A later run succeeded')
    elif counts['skipped']:
        reasons = Counter(r.reason for r in rows if r.status == 'skipped')
        parts.append('Skip reasons: ' + ', '.join(REASONS.get(k, 'No work needed') for k in sorted(reasons)))
    for key in SUM_FIELDS.get(last.task_id, ()):
        values = [r.stats[key] for r in rows if type(r.stats.get(key)) in (int, float)]
        if values:
            label = 'Identities recovered' if key == 'identity_recovered' else STAT_LABELS[key]
            parts.append(f'{label} this period: {sum(values)}')
    fields = LAST_FIELDS.get(last.task_id, ())
    measured = next((r for r in reversed(rows) if any(r.stats.get(k) is not None for k in fields)), None)
    metrics = [f'{STAT_LABELS[key]}: {_value(key, measured.stats[key])}' for key in fields
               if measured is not None and measured.stats.get(key) is not None]
    if metrics:
        stamp = f' (data date {measured.data_date})' if measured.data_date else ''
        parts.append(f'Latest records{stamp}: ' + ', '.join(metrics))
    if last.data_date and (measured is None or measured.data_date != last.data_date):
        parts.append(f'Latest effective data date: {last.data_date}')
    return '. '.join(parts) + '.'


def summarize_digest(events, *, start, end, created, unconfirmed=0):
    """Use only validated aggregate receipts; snapshot counters are never summed."""
    # Preserve historical digests and the receipts backing them.
    if datetime.fromtimestamp(end, LOCAL) >= datetime(2026, 12, 15, tzinfo=LOCAL):
        events = [event for event in events if not event.task_id.startswith("auction-")]
    unique = {event.event_id: event for event in events}
    grouped = defaultdict(list)
    for event in sorted(unique.values(), key=lambda r: (r.finished_at, r.event_id)):
        grouped[event.task_id, event.node].append(event)
    unresolved = [rows for rows in grouped.values() if _effective(rows).status in ('failed', 'blocked')]
    attention = len(unresolved) + bool(unconfirmed)
    due = datetime.fromtimestamp(end, LOCAL)
    label = f'{"Morning digest" if due.time() == SLOTS[0] else "Evening digest"} · {due:%Y-%m-%d} · {attention} requiring attention'
    span = f'{datetime.fromtimestamp(start, LOCAL):%m-%d %H:%M} to {due:%m-%d %H:%M} (Beijing time)'
    counts = Counter(event.status for event in unique.values())
    lines = [f'Digest period: {span}',
             f'{_count_label(len(unique), "run")} across {_count_label(len(grouped), "task group")}. ' +
             ', '.join(f'{STATUS[k]}: {counts[k]}' for k in STATUS if counts[k]) + '.',
             f'{_count_label(len(unresolved), "task group")} still need attention.' if len(unresolved) > 1 else
             'One task group still needs attention.' if unresolved else 'No task group currently has a failed or blocked status.']
    if created > end + 60:
        lines.append('This catch-up digest combines the missed delivery windows.')
    delayed = sum(r.finished_at.timestamp() < start for r in unique.values())
    if delayed:
        lines.append(f'Includes {delayed} late or previously pending receipts. Data dates are shown by task.')
    if unconfirmed:
        lines.append(f'Delivery remains unconfirmed for {_count_label(unconfirmed, "earlier digest")}. Review the mail provider records before resending.')
    for section, tasks in SECTIONS:
        entries = [(task, node) for task in tasks for node in ('server', 'quant') if (task, node) in grouped]
        if entries:
            lines.extend(['', section])
            for task, node in entries:
                lines.append(f'{TASKS[task]} ({"Server" if node == "server" else "Quantitative computer"}): ' + _task_text(grouped[task, node]))
    actions = set()
    for rows in unresolved:
        reason = _effective(rows).reason
        if reason in ('waiting_for_quota', 'waiting_for_provider_quota'):
            actions.add('Wait for the next request window and review provider and local request records if limits persist')
        elif reason in ('input_blocked', 'settlement_blocked'):
            actions.add('Check input completeness and missing quotes')
        else:
            actions.add('Check local logs and results for the affected tasks')
    if actions:
        lines.extend(['', 'Follow-up: ' + '. '.join(sorted(actions)) + '.'])
    return label, '\n'.join(lines)


def _prepare(queue, contact, config, thread_id, now, *, require_probe=False, probe_text=None):
    """Freeze one catch-up batch atomically before any SMTP or contact claim."""
    cutoff = latest_slot(now)
    with queue:
        queue.execute('BEGIN IMMEDIATE')
        old = queue.execute("SELECT * FROM digest_batches WHERE state='prepared' ORDER BY slot_at LIMIT 1").fetchone()
        if old and (old['slot_at'] >= cutoff or contact.execute(
                'SELECT 1 FROM scheduled_messages WHERE event_id=?', (old['batch_id'],)).fetchone()):
            return old
        # On first activation, pending arrivals preceding the current boundary
        # are eligible. Already-sent/suppressed history never enters this query.
        earliest = queue.execute('''SELECT MIN(a.received_at) FROM receipt_arrivals a
            JOIN results r USING(event_id) WHERE r.state='pending' ''').fetchone()[0]
        initial = latest_slot(min(now, earliest)) if earliest is not None else cutoff
        queue.execute("INSERT OR IGNORE INTO digest_settings VALUES ('closed_until', ?)", (initial,))
        start = queue.execute("SELECT value FROM digest_settings WHERE key='closed_until'").fetchone()[0]
        if old:
            # Under the delivery lock, a never-claimed older preparation can be
            # superseded by one catch-up batch. Keep its text/members for audit.
            queue.execute("UPDATE digest_batches SET state='superseded' WHERE batch_id=?", (old['batch_id'],))
            queue.execute('''UPDATE results SET state='pending' WHERE state='digest_reserved'
                AND event_id IN (SELECT event_id FROM digest_members WHERE batch_id=?)''', (old['batch_id'],))
            start = old['start_at']
        if cutoff <= start:
            return None
        # An interrupted legacy per-result send must not be replayed in a digest.
        claims = {r[0] for r in contact.execute('SELECT event_id FROM scheduled_messages')}
        candidates = queue.execute('''SELECT r.* FROM results r JOIN receipt_arrivals a USING(event_id)
            WHERE r.state='pending' AND a.received_at < ? ORDER BY a.received_at, r.event_id''', (cutoff,)).fetchall()
        events = []
        for row in candidates:
            if row['event_id'] in claims:
                queue.execute("UPDATE results SET state='previously_claimed' WHERE event_id=?", (row['event_id'],))
            else:
                events.append(TaskResult.model_validate_json(row['payload']))
        queue.execute("UPDATE digest_settings SET value=? WHERE key='closed_until'", (cutoff,))
        if not events:
            return None
        if require_probe and probe_text is None:
            # Release the SQLite writer lock before the network probe. Retry
            # preparation under the same delivery lock with the finished result.
            queue.rollback()
            return _PROBE_REQUIRED
        unconfirmed = queue.execute("SELECT COUNT(*) FROM digest_batches WHERE state='failed_or_ambiguous'").fetchone()[0]
        label, text = summarize_digest(events, start=start, end=cutoff, created=now, unconfirmed=unconfirmed)
        if probe_text is not None:
            text = probe_text + '\n\n' + text
        batch_id = uuid4().hex
        mid = make_msgid(idstring='deepstock-digest', domain=config.mailbox.split('@')[-1])
        queue.execute('INSERT INTO digest_batches VALUES (?,?,?,?,?,?,?,?,?)',
                      (batch_id, cutoff, start, now, thread_id, mid, label, text, 'prepared'))
        queue.executemany('INSERT INTO digest_members VALUES (?,?)', ((e.event_id, batch_id) for e in events))
        queue.executemany("UPDATE results SET state='digest_reserved' WHERE event_id=?", ((e.event_id,) for e in events))
        return queue.execute('SELECT * FROM digest_batches WHERE batch_id=?', (batch_id,)).fetchone()


def _finish(queue, batch_id, state):
    with queue:
        queue.execute('UPDATE digest_batches SET state=? WHERE batch_id=?', (state, batch_id))
        queue.execute('''UPDATE results SET state=? WHERE event_id IN
            (SELECT event_id FROM digest_members WHERE batch_id=?)''', ('digest_' + state, batch_id))


def _notify_locked(contact, config, sender, *, thread_id, now, health_probe=None):
    from deepstock.session_mail import contact_text, search_token
    queue = outbox(config.root)
    try:
        batch = _prepare(queue, contact, config, thread_id, now, require_probe=health_probe is not None)
        if batch is _PROBE_REQUIRED:
            try:
                probe_text = health_probe()
            except Exception:
                probe_text = 'Norgate connectivity: Not verified — health check failed.'
            batch = _prepare(queue, contact, config, thread_id, now, probe_text=probe_text)
        if batch is None:
            return 0
        session = {'thread_id': batch['thread_id'], 'final_text': batch['final_text'], 'scheduled_digest': True}
        with contact:
            claim = contact.execute('''INSERT OR IGNORE INTO scheduled_messages VALUES (?,?,?,?,?,?,?)''',
                (batch['batch_id'], batch['message_id'], batch['thread_id'], 'scheduled-digest',
                 batch['final_text'], 'sending', now))
            if claim.rowcount:
                contact.execute('INSERT INTO message_tokens VALUES (?,?)', (batch['message_id'], search_token(batch['message_id'])))
                contact.execute('INSERT INTO outbound_text VALUES (?,?)',
                    (batch['message_id'], contact_text(session, task_label=batch['task_label'])))
        if not claim.rowcount:
            state = contact.execute('SELECT state FROM scheduled_messages WHERE event_id=?', (batch['batch_id'],)).fetchone()[0]
            if state == 'sending':
                with contact:
                    contact.execute("UPDATE scheduled_messages SET state='failed_or_ambiguous' WHERE event_id=?",
                                    (batch['batch_id'],))
            _finish(queue, batch['batch_id'], 'sent' if state == 'sent' else 'failed_or_ambiguous')
            return 0
        try:
            sender(config, session, batch['message_id'], task_label=batch['task_label'])
        except Exception:
            state = 'failed_or_ambiguous'
        else:
            state = 'sent'
        with contact:
            contact.execute('UPDATE scheduled_messages SET state=? WHERE event_id=?', (state, batch['batch_id']))
        _finish(queue, batch['batch_id'], state)
        return int(state == 'sent')
    finally:
        queue.close()


def notify_digest(contact, config, sender, *, thread_id, now=None, health_probe=None):
    now = datetime.now(timezone.utc).timestamp() if now is None else now
    with _delivery_lock(config.root) as acquired:
        if not acquired:
            return 0
        return _notify_locked(contact, config, sender, thread_id=thread_id, now=now, health_probe=health_probe)
