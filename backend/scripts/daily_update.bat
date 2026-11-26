@echo off
cd /d "c:\Users\kalpd\OneDrive\Desktop\SGP\backend"
echo ==== Daily Market Update: %date% %time% ==== >> daily_update.log
"c:\Users\kalpd\OneDrive\Desktop\SGP\backend\venv\Scripts\python.exe" -c "from datetime import datetime; from zoneinfo import ZoneInfo; from app.market_calendar import is_nse_trading_day; from app.routers.operations import _run_refresh; now = datetime.now(ZoneInfo('Asia/Kolkata')).date(); print('NSE trading day:', now) if is_nse_trading_day(now) else print('Skipping NSE holiday/weekend:', now); _run_refresh() if is_nse_trading_day(now) else None" >> daily_update.log 2>&1
echo ==== Finished: %date% %time% ==== >> daily_update.log
