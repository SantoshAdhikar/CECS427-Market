### Export & Styling (screenshots-ready)
You can export a PNG for each round (plus a final image) and customize sizes:

```bash
python ./market_strategy.py market.gml --plot --interactive \
  --save-dir plots --no-show --dpi 220 \
  --font-size 12 --buyer-size 900 --seller-size 1300 --x-gap 2.4
