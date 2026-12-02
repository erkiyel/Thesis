from __future__ import annotations
import csv,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'source'))
import revenue_forecast
source=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'monthly_revenue_privacy_safe.csv'
rows=[]
with source.open(newline='',encoding='utf-8-sig') as f:
 for row in csv.DictReader(f):
  if row.get('month') and row.get('revenue_php') not in ('',None): rows.append({'date':row['month']+'-01','salesAmount':float(row['revenue_php'])})
result=revenue_forecast.forecast(rows,3,detailed_diagnostics=True)
print(json.dumps({'predictionTarget':result['predictionTarget'],'historicalStartDate':result['historicalStartDate'],'historicalEndDate':result['historicalEndDate'],'trainingObservationCount':result['trainingObservationCount'],'oneStepEvaluation':result['oneStepEvaluation'],'fixedOriginEvaluation':result['modelComparisons'],'futureForecast':result['forecastMonthlyRevenue'],'modelConfig':result['modelConfig'],'runtimeVersions':result['runtimeVersions']},indent=2))
