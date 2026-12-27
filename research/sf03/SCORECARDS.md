# SF03 · Strategy scorecards

Use with the [research report](README.md). All three tests use candidate-day observations from July 2025 through September 2026. Primary comparisons weight dates equally. Trade summaries weight observed trades equally. Early and later are separate replay windows. A hit is an entry-relative high touch. The mean time in parentheses counts trading sessions among hits only, with entry day equal to one.

## Continuation · 10 sessions

1550 picks on 310 dates, 1542 measured exits. SF03 date-weighted net -0.24%, 95% block interval -1.07% to 0.79%. Compared with SF02 H the change was +0.18 percentage points (-0.20 to +0.59, Holm p = 0.7428). Compared with reconstructed v3.2 the change was +0.81 points (+0.15 to +1.40, diagnostic only).

Gross mean 0.36%. Net at 30, 60 and 100 basis points was 0.06%, -0.24% and -0.64%. Next-close entry returned -0.13%. Gross relative returns were +0.25 points versus eligible sector peers and +0.50 points versus the eligible market. Mean favorable and adverse excursions were 4.77% and -4.37%. Median net -0.58%. Net positive on 43.51% of measured exits.

| Model | Net payoff | 7% touch | MAE | Max DD | Sharpe | Sortino |
|---|---|---|---|---|---|---|
| hierarchical | -0.07% | 24.45% | -4.56% | -15.54% | -0.12 | -0.16 |
| omit_compression | -0.17% | 26.51% | -5.13% | -19.77% | -0.25 | -0.32 |
| breadthOnly | -0.19% | 28.55% | -5.14% | -19.31% | -0.22 | -0.29 |
| sf03 | -0.24% | 21.21% | -4.37% | -15.21% | -0.4 | -0.52 |
| omit_relative | -0.26% | 20.52% | -4.25% | -13.14% | -0.44 | -0.57 |
| simple | -0.30% | 38.02% | -6.71% | -26.03% | -0.27 | -0.35 |
| omit_baseFlow | -0.36% | 20.38% | -4.43% | -16.03% | -0.61 | -0.79 |
| SF02 | -0.42% | 23.70% | -4.85% | -17.04% | -0.6 | -0.76 |
| sectorFirst | -0.43% | 24.13% | -4.82% | -20.04% | -0.68 | -0.88 |
| omit_impulseQ | -0.53% | 19.20% | -4.51% | -19.16% | -1.02 | -1.31 |
| standalone | -0.65% | 18.43% | -4.58% | -19.57% | -1.22 | -1.55 |
| stockRidge | -0.67% | 35.64% | -6.25% | -29.33% | -0.9 | -1.18 |
| jointRidge | -0.78% | 34.28% | -6.28% | -31.34% | -1.04 | -1.35 |
| overlayA | -0.96% | 31.09% | -6.16% | -28.59% | -1.32 | -1.65 |
| relativeOnly | -1.01% | 33.70% | -6.62% | -29.85% | -1.34 | -1.67 |
| A | -1.06% | 31.57% | -6.47% | -30.56% | -1.41 | -1.77 |

| Hold | Measured | Net | 3% (days) | 5% (days) | 7% (days) | 10% (days) | 15% (days) | 20% (days) |
|---|---|---|---|---|---|---|---|---|
| 5 | 1547 | -0.47% | 40.59% (2.7) | 20.69% (3.2) | 10.08% (3.5) | 3.17% (3.9) | 0.65% (4.2) | 0.26% (4.8) |
| 10 | 1542 | -0.24% | 56.36% (4.1) | 34.95% (5.1) | 21.21% (5.7) | 10.89% (6.6) | 3.63% (7.3) | 1.43% (7.5) |
| 20 | 1541 | 0.10% | 69.95% (6.1) | 52.04% (8.3) | 38.09% (10.1) | 23.62% (11.5) | 9.67% (12.0) | 4.54% (12.8) |

| Stop | 7% first | Tied bar | Net payoff |
|---|---|---|---|
| 3% | 17.96% | 0.00% | -0.61% |
| 5% | 19.84% | 0.00% | -0.56% |
| 7% | 20.62% | 0.00% | -0.49% |

| Regime | Picks | Net | 7% touch | MAE |
|---|---|---|---|---|
| Flat or declining | 710 | 0.03% | 22.99% | -4.61% |
| Rising | 840 | -0.47% | 19.69% | -4.17% |

## Reversal · 10 sessions

1532 picks on 309 dates, 1529 measured exits. SF03 date-weighted net -1.67%, 95% block interval -2.70% to -0.63%. Compared with SF02 G the change was -0.04 percentage points (-0.35 to +0.25, Holm p = 0.8010). Compared with reconstructed v3.2 the change was -0.15 points (-0.59 to +0.29, diagnostic only).

Gross mean -1.09%. Net at 30, 60 and 100 basis points was -1.39%, -1.69% and -2.09%. Next-close entry returned -1.32%. Gross relative returns were -1.04 points versus eligible sector peers and -0.94 points versus the eligible market. Mean favorable and adverse excursions were 5.69% and -6.33%. Median net -2.52%. Net positive on 34.60% of measured exits.

| Model | Net payoff | 7% touch | MAE | Max DD | Sharpe | Sortino |
|---|---|---|---|---|---|---|
| breadthOnly | -0.92% | 28.24% | -5.54% | -29.65% | -1.22 | -1.6 |
| sectorFirst | -0.97% | 29.99% | -5.55% | -33.18% | -1.35 | -1.79 |
| jointRidge | -1.00% | 26.86% | -5.57% | -32.16% | -1.43 | -1.85 |
| stockRidge | -1.09% | 26.16% | -5.57% | -33.15% | -1.61 | -2.05 |
| hierarchical | -1.27% | 28.40% | -5.85% | -37.45% | -1.76 | -2.22 |
| omit_divergent | -1.54% | 27.39% | -6.15% | -40.24% | -2.19 | -2.72 |
| A | -1.54% | 30.46% | -6.49% | -43.67% | -1.94 | -2.4 |
| omit_turn | -1.58% | 27.84% | -6.15% | -42.05% | -2.27 | -2.82 |
| overlayA | -1.61% | 29.93% | -6.52% | -42.96% | -2.14 | -2.61 |
| SF02 | -1.64% | 27.55% | -6.24% | -42.15% | -2.27 | -2.83 |
| sf03 | -1.69% | 28.12% | -6.33% | -43.36% | -2.35 | -2.91 |
| relativeOnly | -1.74% | 29.67% | -6.63% | -46.11% | -2.22 | -2.77 |
| simple | -1.78% | 27.94% | -6.43% | -45.92% | -2.36 | -2.89 |
| omit_support | -1.80% | 27.32% | -6.35% | -44.65% | -2.5 | -3.06 |
| omit_structure | -1.84% | 27.36% | -6.53% | -46.02% | -2.48 | -3.06 |
| standalone | -1.87% | 27.80% | -6.43% | -46.55% | -2.62 | -3.24 |

| Hold | Measured | Net | 3% (days) | 5% (days) | 7% (days) | 10% (days) | 15% (days) | 20% (days) |
|---|---|---|---|---|---|---|---|---|
| 5 | 1531 | -1.35% | 45.13% (2.3) | 26.39% (2.8) | 15.87% (2.9) | 7.97% (3.1) | 3.20% (3.0) | 1.50% (3.4) |
| 10 | 1529 | -1.69% | 57.36% (3.4) | 41.14% (4.5) | 28.12% (4.9) | 16.48% (5.5) | 7.06% (5.7) | 3.73% (5.9) |
| 20 | 1524 | -2.16% | 67.91% (5.2) | 53.67% (7.0) | 41.14% (8.1) | 27.56% (9.4) | 14.76% (10.7) | 8.60% (11.5) |

| Stop | 7% first | Tied bar | Net payoff |
|---|---|---|---|
| 3% | 18.51% | 0.33% | -1.38% |
| 5% | 24.40% | 0.07% | -1.52% |
| 7% | 26.68% | 0.07% | -1.61% |

| Regime | Picks | Net | 7% touch | MAE |
|---|---|---|---|---|
| Flat or declining | 707 | -0.92% | 32.15% | -6.31% |
| Rising | 825 | -2.34% | 24.67% | -6.35% |

## Shadow · 5 sessions

1550 picks on 310 dates, 1549 measured exits. SF03 date-weighted net -0.45%, 95% block interval -0.97% to 0.20%. Compared with SF02 I the change was +0.15 percentage points (-0.02 to +0.35, Holm p = 0.4648). Compared with reconstructed v3.2 the change was +0.09 points (-0.15 to +0.36, diagnostic only).

Gross mean 0.15%. Net at 30, 60 and 100 basis points was -0.15%, -0.45% and -0.85%. Next-close entry returned -0.31%. Gross relative returns were +0.13 points versus eligible sector peers and +0.29 points versus the eligible market. Mean favorable and adverse excursions were 3.73% and -3.43%. Median net -1.08%. Net positive on 39.38% of measured exits.

| Model | Net payoff | 7% touch | MAE | Max DD | Sharpe | Sortino |
|---|---|---|---|---|---|---|
| omit_closing | -0.39% | 15.82% | -3.36% | -25.47% | -1.15 | -1.54 |
| breadthOnly | -0.44% | 14.90% | -3.37% | -25.44% | -1.1 | -1.5 |
| omit_independentMove | -0.44% | 15.49% | -3.40% | -26.24% | -1.37 | -1.83 |
| omit_activation | -0.45% | 14.59% | -3.42% | -27.88% | -1.36 | -1.79 |
| sf03 | -0.45% | 15.43% | -3.43% | -26.45% | -1.33 | -1.75 |
| omit_gapQ | -0.46% | 15.75% | -3.45% | -27.97% | -1.35 | -1.79 |
| simple | -0.46% | 13.03% | -3.28% | -27.07% | -1.3 | -1.73 |
| hierarchical | -0.47% | 14.66% | -3.37% | -28.89% | -1.46 | -1.93 |
| stockRidge | -0.49% | 19.55% | -3.90% | -31.62% | -1.25 | -1.67 |
| jointRidge | -0.49% | 19.81% | -3.92% | -32.15% | -1.23 | -1.66 |
| standalone | -0.50% | 15.49% | -3.50% | -28.70% | -1.45 | -1.9 |
| A | -0.54% | 15.63% | -3.54% | -31.49% | -1.57 | -1.97 |
| overlayA | -0.54% | 15.50% | -3.52% | -31.74% | -1.6 | -2.02 |
| SF02 | -0.60% | 14.40% | -3.52% | -33.23% | -1.81 | -2.31 |
| sectorFirst | -0.64% | 13.36% | -3.34% | -34.60% | -1.9 | -2.46 |
| relativeOnly | -0.65% | 14.14% | -3.50% | -35.53% | -1.95 | -2.49 |

| Hold | Measured | Net | 3% (days) | 5% (days) | 7% (days) | 10% (days) | 15% (days) | 20% (days) |
|---|---|---|---|---|---|---|---|---|
| 5 | 1549 | -0.45% | 43.96% (2.6) | 25.69% (2.9) | 15.43% (3.3) | 7.49% (3.5) | 2.07% (3.2) | 0.77% (3.7) |
| 10 | 1548 | -0.48% | 58.14% (3.8) | 39.66% (4.6) | 27.52% (5.2) | 15.44% (5.8) | 5.75% (6.2) | 2.20% (6.5) |
| 20 | 1544 | -0.40% | 70.14% (5.6) | 55.76% (7.6) | 42.16% (8.7) | 27.20% (10.0) | 13.80% (11.6) | 6.74% (12.5) |

| Stop | 7% first | Tied bar | Net payoff |
|---|---|---|---|
| 3% | 13.11% | 0.26% | -0.82% |
| 5% | 14.98% | 0.00% | -0.69% |
| 7% | 15.36% | 0.00% | -0.53% |

| Regime | Picks | Net | 7% touch | MAE |
|---|---|---|---|---|
| Flat or declining | 710 | -0.22% | 17.89% | -3.42% |
| Rising | 840 | -0.65% | 13.35% | -3.44% |

## Sector prediction

Top three outside the upper quartile, equally weighted by date. Sector outcomes are descriptive close returns before costs. The top-quartile column measures entry based on the trailing 20-day rank five sessions later.

| Universe | Ranking | 2D | 3D | 4D | 5D | 7D | 10D | Top quartile |
|---|---|---|---|---|---|---|---|---|
| dated | momentum | 0.03% | 0.04% | 0.07% | 0.07% | 0.08% | 0.15% | 27.97% |
| dated | short | -0.01% | -0.02% | 0.01% | 0.01% | 0.02% | 0.05% | 21.97% |
| dated | acceleration | -0.09% | -0.11% | -0.13% | -0.14% | -0.15% | -0.10% | 11.15% |
| dated | emerging | 0.02% | 0.02% | 0.02% | -0.01% | -0.03% | 0.01% | 15.86% |
| dated | durable | 0.02% | 0.02% | 0.03% | 0.03% | 0.01% | 0.06% | 25.83% |
| dated | ridge | -0.04% | -0.02% | -0.02% | -0.04% | -0.03% | -0.02% | 16.29% |
| industry | momentum | -0.03% | -0.05% | -0.03% | -0.05% | -0.09% | -0.09% | 31.08% |
| industry | short | -0.04% | -0.02% | -0.00% | -0.00% | 0.06% | 0.11% | 25.51% |
| industry | acceleration | -0.19% | -0.23% | -0.25% | -0.24% | -0.20% | -0.13% | 12.70% |
| industry | emerging | -0.06% | -0.13% | -0.13% | -0.14% | -0.18% | -0.16% | 16.18% |
| industry | durable | -0.03% | -0.06% | -0.08% | -0.09% | -0.11% | -0.09% | 29.96% |
| industry | ridge | -0.00% | -0.05% | -0.07% | -0.11% | -0.23% | -0.22% | 13.08% |
| static | momentum | 0.04% | 0.13% | 0.17% | 0.16% | 0.22% | 0.19% | 38.11% |
| static | short | -0.03% | 0.01% | 0.08% | 0.12% | 0.19% | 0.34% | 30.13% |
| static | acceleration | 0.02% | 0.03% | 0.05% | 0.08% | 0.12% | 0.22% | 14.94% |
| static | emerging | -0.08% | -0.14% | -0.15% | -0.14% | -0.09% | 0.01% | 20.80% |
| static | durable | 0.02% | 0.11% | 0.14% | 0.18% | 0.28% | 0.43% | 37.06% |
| static | ridge | 0.03% | 0.06% | 0.10% | 0.08% | 0.11% | 0.19% | 31.47% |
| official | momentum | 0.00% | 0.02% | 0.01% | -0.02% | -0.01% | 0.03% | 25.52% |
| official | short | 0.00% | -0.01% | -0.02% | -0.08% | -0.09% | -0.10% | 21.10% |
| official | acceleration | 0.05% | 0.07% | 0.08% | 0.10% | 0.12% | 0.25% | 15.36% |
| official | emerging | 0.02% | 0.02% | -0.02% | -0.06% | -0.02% | 0.03% | 18.30% |
| official | durable | -0.00% | 0.00% | -0.02% | -0.05% | -0.09% | -0.04% | 25.29% |
| official | ridge | 0.03% | 0.02% | -0.00% | -0.02% | -0.06% | -0.05% | 18.53% |
