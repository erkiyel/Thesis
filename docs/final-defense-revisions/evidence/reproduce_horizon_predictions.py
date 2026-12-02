from __future__ import annotations
import csv,json,math,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'source'))
import revenue_forecast
records=[]
with (HERE/'monthly_revenue_privacy_safe.csv').open(newline='',encoding='utf-8-sig') as f:
 for r in csv.DictReader(f):
  records.append({'date':r['month']+'-01','salesAmount':float(r['revenue_php'])})
all_rows=[]; summaries={}
for h in (1,2,3):
 result=revenue_forecast.forecast(records,3,evaluation_horizon=h,detailed_diagnostics=True)
 summaries[str(h)]={'folds':{},'evaluationPeriods':[]}
 for comp in result['modelComparisons']:
  preds=comp['evaluationPredictions']; errors=[p['predictedRevenue']-p['actualRevenue'] for p in preds]
  mape=[abs(e/p['actualRevenue'])*100 for e,p in zip(errors,preds) if p['actualRevenue']!=0]
  independently={'mae':round(sum(abs(e) for e in errors)/len(errors),2),'mape':round(sum(mape)/len(mape),2) if mape else None,'rmse':round(math.sqrt(sum(e*e for e in errors)/len(errors)),2),'testObservations':len(preds)}
  expected=comp['metrics']
  assert independently['mae']==expected['mae'] and independently['mape']==expected['mape'] and independently['rmse']==expected['rmse']
  summaries[str(h)]['folds'][comp['modelType']]={'count':comp['evaluationExecution']['evaluationFolds'],'metrics':independently}
  for p in preds:
   all_rows.append({'horizon':h,'method':comp['modelType'],'originPeriod':p['originPeriod'],'targetPeriod':p['period'],'leadMonth':p['horizon'],'actualRevenue':p['actualRevenue'],'predictedRevenue':p['predictedRevenue'],'absoluteError':p['absoluteError'],'absolutePercentageError':p['absolutePercentageError']})
  if not summaries[str(h)]['evaluationPeriods']:
   summaries[str(h)]['evaluationPeriods']=[p['period'] for p in preds]
with (HERE/'fixed_origin_horizons_1_to_3_predictions_2026-12-01.csv').open('w',newline='',encoding='utf-8') as f:
 fields=['horizon','method','originPeriod','targetPeriod','leadMonth','actualRevenue','predictedRevenue','absoluteError','absolutePercentageError']
 w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(all_rows)
(HERE/'fixed_origin_horizons_1_to_3_summary_2026-12-01.json').write_text(json.dumps(summaries,indent=2),encoding='utf-8')
print(f'PASS: {len(all_rows)} individual horizon prediction rows; all 15 horizon/model metric sets independently matched.')
