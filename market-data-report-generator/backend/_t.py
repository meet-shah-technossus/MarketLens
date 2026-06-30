import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
def sz(p): return Image.open(p).size if p and os.path.exists(p) else "FAILED/None"
async def main():
    from screenshotter.nse import NSEScreenshotter, NSE_HOME
    async with NSEScreenshotter() as s:
        ctx, page = await s.new_isolated_page()
        try:
            await page.goto(NSE_HOME, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(4000); await s._dismiss_banners(page)
            p = await s.capture_market_breadth(page)
            print("MKT_BREADTH:", sz(p), flush=True)
        finally: await ctx.close()
    from screenshotter.investing_chart import InvestingChartScreenshotter, BANKNIFTY_BASE
    async with InvestingChartScreenshotter() as s:
        p = await s._capture_one(BANKNIFTY_BASE, "1D", "banknifty_daily")
        print("BANKNIFTY_DAILY:", sz(p), flush=True)
    print("DONE", flush=True)
asyncio.run(main())
