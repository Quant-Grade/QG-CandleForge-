# CandleForge

**A one-minute candle auditor for multi-exchange market data** · [Quant-Grade](https://github.com/Quant-Grade) / RaveBear

Both feeds have a candle at 09:23. Both missed 09:05. If I ask the collector for everything *since the last candle*, I can run it all day and never get that minute back.

CandleForge checks the requested time window against the actual records for each venue. This public edition includes a working CSV auditor, a repair simulation and an offline dashboard with synthetic data.

[**Download the interactive replay**](https://raw.githubusercontent.com/Quant-Grade/QG-CandleForge-/main/demo.html) · [Get the whole project](https://github.com/Quant-Grade/QG-CandleForge-/archive/refs/heads/main.zip) · [Read the engineering notes](https://github.com/Quant-Grade/Quant-Grade/blob/main/projects/candleforge.md)

![North price candles with coverage strips for both venues. Seven missing records form four repair ranges. South has one conflict.](art/coverage.svg)

## Take it for a spin

Save [demo.html](demo.html) and open it in a browser. If GitHub shows the source, use **Download raw file**. Everything needed for the replay is in that one file.

1. Switch between **North** and **South**. Look for the amber gaps in the two coverage strips. The same minute can be absent on both feeds.
2. Select **Repair next gap** four times. Each step applies one range from the recovery sample. Watch the count fall from seven missing records to zero.
3. Select **Run again**. The second pass has nothing left to request.
4. Expand **Review the two South candles**. The purple mark stays on the chart for a reason.

## Forty-eight timestamps, forty-seven unambiguous candles

![After repair, all 48 timestamps are present. The South chart leaves the disputed candle at 09:18 unresolved.](art/repaired.svg)

At 09:18 two South records agree on the open, high, low and volume. One closes at **126** and the other at **123**. Choosing the last arrival would make the chart depend on file order. The auditor keeps both versions for review and the chart leaves that candle undrawn.

North has a different problem. The 09:10 candle arrives twice with identical values. It occupies one slot and increments the repeat count. A duplicate never compensates for a missing minute elsewhere.

| Pass | Present | Missing | Repair ranges | Conflicts | Identical repeats |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 41 / 48 | 7 | 4 | 1 | 1 |
| After repair | 48 / 48 | 0 | 0 | 1 | 1 |
| Repeat | 48 / 48 | 0 | 0 | 1 | 1 |

## Run the auditor

Use Python 3.11 or newer from the project directory. The standard library is enough.

```sh
python candleforge.py
python -m unittest -v
```

The first command reads [the observed candles](sample/observed.csv) and [the recovery sample](sample/recovery.csv). It prints the gaps, tries the repair in memory and repeats the check. Neither input file changes.

### Check your own CSV

Use this header in this order. Each row represents one minute by its opening time. Include a UTC offset or `Z`.

```csv
venue,symbol,time,open,high,low,close,volume
North,DEMO-USD,2026-01-01T09:00:00Z,112,115,110,114,27
```

```sh
python candleforge.py sample/observed.csv --symbol DEMO-USD --venues North South --start 2026-01-01T09:00Z --end 2026-01-01T09:24Z
```

Replace the file, symbol, venue names and UTC window as needed. Add `--supply sample/recovery.csv` to simulate a repair with a second file of the same format. The tool only reads local files. Keep your own datasets outside the repository.

## How the audit works

- **Build the calendar first.** The window includes its start and excludes its end. A 24-minute window across two venues gives 48 expected records even if one venue delivered nothing.
- **Separate the streams.** The key is the venue, symbol and UTC opening minute. A price from one exchange cannot fill a hole on another.
- **Group adjacent gaps.** North is missing 09:04, 09:05 and 09:06. One request covers `[09:04, 09:07)`. The 09:07 candle is already present.
- **Recount after repair.** A partial response leaves a smaller request on the next pass. No forward filling, price interpolation or overwrite of existing observations.

This example assumes a continuous market with one expected bar per minute. A venue that omits empty intervals needs a separate rule for distinguishing inactivity from data loss. The auditor flags conflicting observations but has no independent source for deciding which one is correct.

## Inside the project

| File | Purpose |
| --- | --- |
| [candleforge.py](candleforge.py) | Validate timestamps, OHLC bounds and volume, then group gaps and compare decimal values. |
| [test_candleforge.py](test_candleforge.py) | Exercise shared outages, absent venues, partial recovery, duplicates, offsets and repeat runs. |
| [build_demo.py](build_demo.py) | Rebuild the two figures and the six replay states from the bundled samples. |
| [template.html](template.html) | Browser controls and layout for the sample walkthrough. |

Run `python build_demo.py` to regenerate the sample walkthrough. Its annotations and controls are specific to the included scenario. Use the command-line auditor for other data.

The wider CandleForge project also handles exchange adapters, storage and collection jobs. This repository isolates the coverage and repair logic so you can inspect it without exchange accounts or network access.
