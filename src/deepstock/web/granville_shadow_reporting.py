"""Bounded aggregate Granville reports; existing performance remains immutable."""
import hashlib

from deepstock.strategies.us.granville_shadow import fingerprint, semantic_identity, validate_bundle
from deepstock.web.models import ProgressEvent, ResearchReport


def ingest(session, value):
    item = validate_bundle(value)
    identity = semantic_identity(value)
    identity['status'] = 'recorded' if item.status == 'already_recorded' else item.status
    digest = fingerprint(identity)
    report_id = 'granville-shadow-' + item.data_date.isoformat() + '-' + digest[:16]
    if session.get(ResearchReport, report_id):
        return {'status': 'already_recorded', 'report_id': report_id}
    text = f'''# US Granville shadow observation

Data date: {item.data_date} · Status: {item.status}. Fixed trend_pullback/time_7 with up to five holdings, a 16% target per new position, and an 80% opening exposure cap.

Prospective plans: {item.planned_sessions} · Valid settled plans: {item.shadow_sessions}/60 · Valuation sessions with no plan: {item.missed_plan_sessions} · Input blocks: {item.coverage_failures}.

After 60 valid settlements, review process and costs manually. Simulated next-open fills require previously saved intents. Missing plans are not reconstructed.
Adjusted economic units track research exposure. Actual shares, dividend receipts, and broker fills require separate evidence. IBKR Paper orders remain disabled. WBA and long-history evidence gaps remain.
Source data, plans, fills, and holdings stay on the quantitative computer. Membership is recorded when observed. Historical US and CN performance is retained.

| Comparison | Cumulative return after costs | Maximum drawdown | Sharpe | Costs (USD) | Turnover | Positions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
'''
    for name, metrics in item.summaries.items():
        text += f'| {name} | {metrics.total_return:.4%} | {metrics.max_drawdown:.4%} | {metrics.sharpe} | {metrics.costs_usd:.2f} | {metrics.turnover:.4f} | {metrics.position_count} |\n'
    session.add(ResearchReport(id=report_id, strategy_id='granville_stock_portfolio', run_id=None,
        title='US Granville forward shadow record', report_type='granville_prospective_shadow', as_of_date=item.data_date.isoformat(),
        content=text, artifact_path='artifacts/granville_shadow_node/latest.json', content_hash=hashlib.sha256(text.encode()).hexdigest()))
    session.add(ProgressEvent(id=digest[:32], strategy_id='granville_stock_portfolio', stage='prospective',
        title='US fixed-rule shadow observation', detail=f'As of {item.data_date}: {item.shadow_sessions}/60 valid settlements · {item.status} · Shadow observation.',
        status='current' if item.status in ('recorded', 'already_recorded', 'preflight_ready') else 'blocked',
        source='granville_shadow_node', occurred_at=item.captured_at_utc))
    return {'status': 'published', 'report_id': report_id}
