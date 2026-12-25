"""Windows-local daily full-input capture, fixed targets and prospective ledger."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

import exchange_calendars as xcals
import numpy as np
import pandas as pd

from deepstock.adx_shadow import POLICY, SettlementBlocked, advance, build_targets, bundle, open_state, validate_bundle
from deepstock.data.capture import capture_response
from deepstock.data.publication import valid_upstream
from deepstock.data.store import DataStore, read_clean_csv, write_json
from deepstock.web.config import settings
from deepstock.us_observation_clock import PlanCutoffMissed, completed_session, require_before_next_open
from scripts.rerun_clean_research import capture_code_provenance
from scripts import publish_data_catalog as catalog
from deepstock.strategies.cn.auction.forward import _command_lock


def capture(folder, day, code):
    import norgatedata as n
    from deepstock.data.membership_contract import load_effective_membership_contract
    from deepstock.data.membership import native_membership_view
    import importlib.metadata
    contract,_=load_effective_membership_contract()
    if importlib.metadata.version('norgatedata')!=contract['package_version']:
        raise ValueError('Reviewed Norgate version required')
    start=POLICY['source_start']
    cal=xcals.get_calendar('XNYS',start=start,end=day).sessions.tz_localize(None)
    symbols=sorted(n.watchlist_symbols('S&P 500 Current & Past'))
    if not symbols or len(symbols)!=len(set(symbols)):
        raise ValueError('Complete unique historical list required')
    etfs=['SPY','QQQ','IWM','TLT','IEF','GLD','SHY']
    allbars=[]; members=pd.DataFrame(False,index=cal,columns=symbols)
    failures=[]; versions=[]; records=[]
    for i,symbol in enumerate([*symbols,*etfs]):
        try:
            first,last=n.first_quoted_date(symbol),n.last_quoted_date(symbol)
            if first is None:
                raise ValueError('Quote lifetime unknown')
            meta={'symbol':symbol,'assetid':n.assetid(symbol),'first':str(first),'last':str(last) if last else None}
            versions.append(capture_response('Norgate','adx-quote-life',meta,'US',restricted=True))
            alive=cal[(cal>=pd.Timestamp(first)) & (cal<=pd.Timestamp(last) if last else True)]
            if not len(alive):
                records.append({**meta,'outside_lifetime':True})
                continue
            frame=pd.DataFrame(n.price_timeseries(symbol,stock_price_adjustment_setting=n.StockPriceAdjustmentType.TOTALRETURN,
                padding_setting=n.PaddingType.NONE,start_date=start,end_date=day))
            versions.append(capture_response('Norgate','adx-'+symbol,frame,'US',restricted=True))
            if frame.empty or not {'Date','Open','High','Low','Close','Turnover'}.issubset(frame):
                raise ValueError('Required OHLC/turnover missing')
            observed=pd.DatetimeIndex(pd.to_datetime(frame.Date))
            if observed.has_duplicates or not observed.is_monotonic_increasing or len(observed.difference(alive)):
                raise ValueError('Invalid quote calendar')
            bars=pd.DataFrame({'date':observed,'symbol':symbol,'adjusted_close':frame.Close.to_numpy(),
                'adjusted_high':frame.High.to_numpy(),'adjusted_low':frame.Low.to_numpy(),
                'turnover':frame.Turnover.to_numpy()})
            if symbol in symbols:
                native=pd.DataFrame(n.index_constituent_timeseries(symbol,'S&P 500',padding_setting=n.PaddingType.ALLMARKETDAYS,
                    start_date=start,end_date=day))
                versions.append(capture_response('Norgate','adx-member-'+symbol,native,'US',restricted=True))
                view,_,quality=native_membership_view(native,cal,symbol,first,last,start)
                if quality['missing_required_sessions']:
                    raise ValueError('Unknown effective membership')
                series=view.set_index('date').weight
                members.loc[alive,symbol]=series.reindex(alive).to_numpy(dtype=bool)
                if len(alive[members.loc[alive,symbol]].difference(observed)):
                    raise ValueError('Effective-member quote gap')
            elif len(cal.difference(observed)):
                raise ValueError('ETF dates incomplete')
            allbars.append(bars)
            records.append(meta)
        except Exception as error:
            failures.append({'symbol':symbol,'reason':str(error)[:180]})
        if (i+1)%50==0:
            print(json.dumps({'capture_processed':i+1,'capture_failures':len(failures)}),flush=True)
    if sorted(n.watchlist_symbols('S&P 500 Current & Past'))!=symbols:
        failures.append({'symbol':None,'reason':'Universe changed during capture'})
    manifest={'day':day,'source_start':start,'symbols':symbols,'records':records,'versions':versions,'failures':failures,'code':code}
    write_json(folder/'capture.json',manifest)
    input_hash=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    if failures:
        return None,input_hash,len(failures)
    long=pd.concat(allbars,ignore_index=True)
    path=folder/'prices.csv.gz';path.parent.mkdir(parents=True,exist_ok=True)
    long.to_csv(path,index=False,compression='gzip')
    version=DataStore().import_file(path,{'market':'US','provider':'Norgate','restricted':True,'padding':'NONE',
        'origin':'derived_provider_export','upstream_versions':versions,'timezone':'America/New_York'})['id']
    clean=read_clean_csv(path,version=version);clean.date=pd.to_datetime(clean.date)
    manifest['combined_version']=version
    write_json(folder/'capture.json',manifest)
    input_hash=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    prices=clean.pivot(index='date',columns='symbol',values='adjusted_close').reindex(cal)
    prices=prices.reindex(columns=[*symbols,*etfs])
    turnover=clean.pivot(index='date',columns='symbol',values='turnover').reindex(index=cal,columns=symbols)
    spy=clean.loc[clean.symbol.eq('SPY')].set_index('date')
    ohlc=spy[['adjusted_high','adjusted_low','adjusted_close']].rename(columns={'adjusted_high':'high','adjusted_low':'low','adjusted_close':'close'}).reindex(cal)
    return (prices,members,turnover,ohlc),input_hash,0


def publish(value):
    import httpx
    response=httpx.post(settings.public_base_url+'/api/agent/research/adx-shadow',
        headers={'Authorization':'Bearer '+settings.node_token},json=value,timeout=30)
    response.raise_for_status()


def recorded_capture(root: Path, value: dict):
    """Bind the aggregate to the saved plan and its exact native input, including on retries."""
    report = validate_bundle(value)
    if report.status not in ("recorded", "already_recorded") or report.coverage_failures:
        raise ValueError("Only a recorded ADX plan can publish its input catalog")
    uri = (root / "state.sqlite3").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        row = db.execute("SELECT payload FROM plans WHERE date=? AND segment=?",
                         (report.data_date, report.segment)).fetchone()
    if not row or json.loads(row[0])["input_hash"] != report.input_hash:
        raise ValueError("ADX capture differs from the saved plan")
    # The latest directory can belong to a failed attempt. Only a hash match counts.
    for path in sorted((root / "captures").glob("*/capture.json"), reverse=True):
        data = json.loads(path.read_bytes())
        if hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() != report.input_hash:
            continue
        versions = data["versions"]
        if (data["day"] != report.data_date or data["failures"] != [] or not versions
                or not isinstance(versions, list) or not valid_upstream(versions)
                or len(set(versions)) != len(versions) or data["combined_version"] in versions):
            raise ValueError("Incomplete or ambiguous ADX capture")
        return path.parent / "prices.csv.gz", data
    raise ValueError("Saved ADX capture is unavailable")


def catalog_manifests(root: Path, value: dict, store: DataStore):
    """Verify the complete ordered input set before sending any metadata."""
    source, data = recorded_capture(root, value)
    combined = store.resolve_pinned(source, data["combined_version"])
    if (combined["contract"].get("upstream_versions") != data["versions"]
            or Path(combined["source_path"]).resolve() != source.resolve()):
        raise ValueError("ADX combined export does not match the capture")
    result = []
    for version in [*data["versions"], data["combined_version"]]:
        derived = version == data["combined_version"]
        native = combined if derived else store.get(version)
        contract = native["contract"]
        identity = {"source": native["source_path"], "sha256": native["source_sha256"],
                    "rules": native["rules"], "metadata": contract, "node": native["node"]}
        origin = "derived_provider_export" if derived else "provider_response"
        if (native["id"] != version or native["node"] != "quant-computer"
                or hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest() != version
                or native["source_sha256"] != native["raw_sha256"]
                or native["source_name"] != Path(native["source_path"]).name
                or native["market"] != "US" or native["provider"] != "Norgate"
                or contract.get("market") != "US" or contract.get("provider") != "Norgate"
                or native["origin"] != origin or contract.get("origin") != origin
                or contract.get("restricted") is not True or native["preview_allowed"] is not False
                or (not derived and not str(contract.get("endpoint", "")).startswith("adx-"))):
            raise ValueError("Unexpected ADX dataset identity or source")
        if not derived:
            store.verified_path(native, "raw")
        if native.get("clean_file"):
            store.verified_path(native, "clean")
        result.append(catalog.wire_manifest(native))
    return result


def publish_catalog(root: Path, value: dict):
    if not settings.node_token:
        raise ValueError("Missing quantitative node token")
    manifests = catalog_manifests(root, value, DataStore(settings.project_root))
    return catalog.publish(manifests, settings.project_root / "artifacts/data-publication/acknowledged.sqlite3")


def publish_observation(root: Path, value: dict):
    publish(value)
    if value["status"] in ("recorded", "already_recorded"):
        # The earlier inventory snapshot can predate this capture.
        print(json.dumps({"catalog": publish_catalog(root, value)}), flush=True)


def run(args, root):
    if getattr(args, "catalog_only", False):
        print(json.dumps({"catalog": publish_catalog(root, json.loads((root / "latest.json").read_bytes()))}))
        return 0
    if args.publish_only:
        publish(json.loads((root/'latest.json').read_text()))
        return 0
    now=datetime.now(timezone.utc);day=str(completed_session(now).date())
    db=open_state(root/'state.sqlite3')
    try:
        row=db.execute('SELECT payload FROM plans WHERE date=?',(day,)).fetchone()
        if row:
            value=bundle(db,day,json.loads(row[0])['input_hash'],'already_recorded')
            write_json(root/'latest.json',value)
            publish_observation(root, value)
            print(json.dumps({'status':'already_recorded','data_date':day}));return 0
        code=capture_code_provenance()
        if code['tracked_dirty']:
            raise ValueError('Clean committed source required')
        folder=root/'captures'/now.strftime('%Y%m%dT%H%M%S%fZ')
        status='input_blocked';failures=0
        input_hash=hashlib.sha256(json.dumps({'day':day,'code':code},sort_keys=True).encode()).hexdigest()
        try:
            require_before_next_open(day,now)
            try:
                inputs,input_hash,failures=capture(folder,day,code)
            except SystemExit as error:
                raise RuntimeError('Norgate SDK exited before capture completed') from error
            if inputs:
                prices,members,turnover,ohlc=inputs
                targets=build_targets(prices,members,turnover,ohlc)
                if capture_code_provenance()['source_sha256']!=code['source_sha256']:
                    raise ValueError('Source changed during capture')
                ready=datetime.now(timezone.utc)
                require_before_next_open(day,ready)
                status=advance(db,prices.index,prices,targets,input_hash,ready.isoformat())
        except (ValueError,KeyError,RuntimeError) as error:
            if isinstance(error,PlanCutoffMissed):
                status='missed_decision_cutoff'
            else:
                status='settlement_blocked' if isinstance(error,SettlementBlocked) else 'input_blocked'
                failures=max(1,failures)
            write_json(folder/'blocked.json',{'reason':str(error)[:250],'code':code})
        value=bundle(db,day,input_hash,status,failures)
        write_json(root/'latest.json',value)
        publish_observation(root, value)
        print(json.dumps({'status':status,'data_date':day,'shadow_sessions':value['sessions'],'coverage_failures':failures}))
        return 0
    finally:
        db.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    delivery = parser.add_mutually_exclusive_group()
    delivery.add_argument('--publish-only', action='store_true', help='Retry only the saved observation summary')
    delivery.add_argument('--catalog-only', action='store_true', help='Retry only metadata for the latest recorded capture')
    args=parser.parse_args()
    root=settings.project_root/'artifacts/research/adx-shadow-v1'
    with _command_lock(root,'adx-shadow') as acquired:
        if not acquired:
            raise RuntimeError('ADX capture already running')
        return run(args,root)


if __name__=='__main__':
    raise SystemExit(main())
