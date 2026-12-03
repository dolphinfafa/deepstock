"""Aggregate-only ADX publication into existing report/progress types."""
import hashlib
import json
from datetime import datetime
from deepstock.adx_shadow import validate_bundle, semantic_identity
from deepstock.web.models import ResearchReport, ProgressEvent


def ingest(session,value):
    item=validate_bundle(value)
    identity=semantic_identity(value)
    identity['status']='recorded' if item.status in ('recorded','already_recorded') else item.status
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    report_id='adx-shadow-'+item.data_date+'-'+digest[:16]
    if session.get(ResearchReport,report_id):
        return {'status':'already_recorded','report_id':report_id}
    text=f'''# Full ADX routing forward comparison

Data date: {item.data_date} · Observation segment: {item.segment} · Status: {item.status}

Settled sessions: {item.sessions} · ADX regime changes: {item.switches} · Input blocks: {item.coverage_failures}

Manual review requires 126 valid sessions and four switches. Review threshold: {'met' if item.review_ready else 'pending'}.
All history is used for warm-up. Full source data, plans, and holdings stay on the quantitative computer. Orders are disabled.

| Comparison | Cumulative return after costs | Maximum drawdown | Sharpe | Cumulative costs | Turnover |
| --- | ---: | ---: | ---: | ---: | ---: |
'''
    for name,metrics in item.summaries.items():
        text+=f"| {name} | {metrics['total_return']:.4%} | {metrics['max_drawdown']:.4%} | {metrics['sharpe']} | {metrics['transaction_cost']:.4%} | {metrics['turnover']:.4f} |\n"
    session.add(ResearchReport(id=report_id,strategy_id='arc',run_id=None,title='Full ADX routing forward record',
        report_type='prospective_shadow',as_of_date=item.data_date,content=text,
        artifact_path='artifacts/adx_node/latest.json',content_hash=hashlib.sha256(text.encode()).hexdigest()))
    session.add(ProgressEvent(id=digest[:32],strategy_id='arc',stage='prospective',title='ADX forward comparison',
        detail=f"As of {item.data_date}: {item.sessions}/126 settled sessions, {item.switches}/4 switches, {item.status}. Input blocks: {item.coverage_failures}.",
        status='current' if item.status in ('recorded','already_recorded') else 'blocked',source='adx_node',occurred_at=item.captured_at_utc))
    return {'status':'published','report_id':report_id}
