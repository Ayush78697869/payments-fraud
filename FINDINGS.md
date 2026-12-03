# Findings

A development study on the bundled 45 day synthetic sample: 42,705 card payments, 1,231 of them fraud (2.88%). The question is which payments to send to a review team with a fixed daily capacity.

Every number here is rebuilt by `python make_report.py`, and the tables are saved in [results/](results).

## Summary

1. **Ranking by amount is a strong baseline for value.** At 50 reviews a day it queues 86.00% of fraudulent value. A random queue of the same size queues 3.30%.
2. **It is nearly blind to terminal fraud.** It caught 5 of 154 fraud payments made at compromised terminals.
3. **Terminal history closes part of that gap once the queue is large enough.** At 50 a day on the later 16 days it queues 17 of 70 terminal frauds and has the best precision. At 10 or 25 a day the amount ranking still holds more value.
4. **A metric over the whole population can point the other way.** Average precision falls when terminal history is added, even though the top of the ranking improves.

## The fraud in the sample

The simulator plants three kinds of fraud. The scenario labels are used for evaluation only and never enter a ranking.

| Fraud type | How the simulator creates it | Fraud payments |
|---|---|---:|
| Large amount rule | Any payment above 220 units is fraud | 20 |
| Compromised terminal | Two terminals are drawn each day. Every payment on them for the next 28 days is fraud | 154 |
| Customer amount shift | Three customers are drawn each day. For the next 14 days a third of their payments are multiplied by five and marked as fraud | 1,057 |

## 1. Amount is a strong baseline for value

SQL baseline on all 45 days. Each ranking reviews the same number of payments.

| Reviews per day | Ranking | Reviews | Fraud found | Precision | Share of all fraud found | Fraudulent value queued |
|---:|---|---:|---:|---:|---:|---:|
| 10 | Amount | 450 | 398 | 88.44% | 32.33% | 65.65% |
| 10 | Random | 450 | 14 | 3.11% | 1.14% | 0.72% |
| 25 | Amount | 1,125 | 597 | 53.07% | 48.50% | 82.23% |
| 25 | Random | 1,125 | 20 | 1.78% | 1.62% | 1.30% |
| 50 | Amount | 2,250 | 662 | 29.42% | 53.78% | 86.00% |
| 50 | Random | 2,250 | 53 | 2.36% | 4.31% | 3.30% |
| 100 | Amount | 4,500 | 739 | 16.42% | 60.03% | 89.61% |
| 100 | Random | 4,500 | 128 | 2.84% | 10.40% | 8.88% |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="results/capacity_dark.png">
    <img alt="Amount ranking against a random queue at 10, 25, 50 and 100 reviews a day. Fraudulent value queued rises from 65.7% to 89.6% while precision falls from 88.4% to 16.4%." src="results/capacity_light.png" width="830">
  </picture>
</p>

* The first 10 reviews a day hold 65.65% of fraudulent value at 88.44% precision.
* Going from 25 to 50 reviews a day adds 1,125 reviews over the period for 65 more fraud payments and 3.77 more points of value.
* Going from 50 to 100 adds 2,250 reviews for 77 more fraud payments and 3.61 more points.

## 2. The amount queue is blind to terminal fraud

Amount ranking at 50 reviews a day, all 45 days.

| Fraud type | Fraud payments | In the queue | Share |
|---|---:|---:|---:|
| Large amount rule | 20 | 20 | 100.00% |
| Customer amount shift | 1,057 | 637 | 60.26% |
| Compromised terminal | 154 | 5 | 3.25% |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="results/blind_spot_dark.png">
    <img alt="Share of each fraud type that reached the amount queue at 50 reviews a day: large amount rule 20 of 20, customer amount shift 637 of 1,057, compromised terminal 5 of 154." src="results/blind_spot_light.png" width="830">
  </picture>
</p>

Payments at a compromised terminal have ordinary amounts, so a ranking by amount has no reason to pick them. Finding them needs information about the terminal.

## 3. Terminal history helps once the queue is large enough

Two logistic regressions are fit on days 1 to 22. Days 23 to 29 let the training outcomes mature. The comparison uses days 30 to 45, where there are 485 fraud payments, 70 of them at compromised terminals.

* **Customer behavior** uses the log amount, the customer's payment count over the previous seven days, a flag for no history, and the log ratio of the amount to the customer's average over those seven days.
* **Customer and terminal history** adds the number of matured outcomes at the terminal over the previous 30 days and a shrunk terminal fraud rate, frauds / (matured outcomes + 10).

At 50 reviews a day, 800 reviews in total for each ranking:

| Review priority | Precision | Fraud found | Share of all fraud found | Fraudulent value queued | Terminal frauds queued |
|---|---:|---:|---:|---:|---:|
| Amount | 32.75% | 262 of 485 | 54.02% | 86.87% | 1 of 70 |
| Customer behavior | 36.00% | 288 of 485 | 59.38% | 87.75% | 0 of 70 |
| Customer and terminal history | 37.25% | 298 of 485 | 61.44% | 87.46% | 17 of 70 |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="results/model_comparison_dark.png">
    <img alt="Three rankings compared at 50 reviews a day on days 30 to 45. Amount: precision 32.75%, value queued 86.87%, terminal frauds 1 of 70. Customer behavior: precision 36.00%, value queued 87.75%, terminal frauds 0 of 70. Customer and terminal history: precision 37.25%, value queued 87.46%, terminal frauds 17 of 70." src="results/model_comparison_light.png" width="830">
  </picture>
</p>

The same three rankings at every capacity:

| Reviews per day | Review priority | Precision | Share of all fraud found | Fraudulent value queued | Terminal frauds queued |
|---:|---|---:|---:|---:|---:|
| 10 | Amount | 97.50% | 32.16% | 67.33% | 0 of 70 |
| 10 | Customer behavior | 96.25% | 31.75% | 62.06% | 0 of 70 |
| 10 | Customer and terminal history | 83.12% | 27.42% | 54.31% | 6 of 70 |
| 25 | Amount | 58.25% | 48.04% | 82.96% | 0 of 70 |
| 25 | Customer behavior | 63.00% | 51.96% | 82.33% | 0 of 70 |
| 25 | Customer and terminal history | 59.75% | 49.28% | 78.77% | 12 of 70 |
| 50 | Amount | 32.75% | 54.02% | 86.87% | 1 of 70 |
| 50 | Customer behavior | 36.00% | 59.38% | 87.75% | 0 of 70 |
| 50 | Customer and terminal history | 37.25% | 61.44% | 87.46% | 17 of 70 |
| 100 | Amount | 18.25% | 60.21% | 90.12% | 2 of 70 |
| 100 | Customer behavior | 19.44% | 64.12% | 89.93% | 2 of 70 |
| 100 | Customer and terminal history | 20.50% | 67.63% | 90.95% | 20 of 70 |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="results/frontier_dark.png">
    <img alt="Fraudulent value queued and terminal frauds queued for the three rankings at 10, 25, 50 and 100 reviews a day. With terminal history the queue holds 6, 12, 17 and 20 terminal frauds." src="results/frontier_light.png" width="830">
  </picture>
</p>

* **10 a day.** Amount is best, with 97.50% precision and 67.33% of fraudulent value. The terminal model queues 6 terminal frauds but holds only 54.31% of value.
* **25 a day.** The customer model has the best precision at 63.00%. Amount still holds the most value at 82.96%.
* **50 a day.** The terminal model has the best precision at 37.25% and finds the most fraud. Its share of value is 0.29 points below the customer model and 0.59 points above amount.
* **100 a day.** The terminal model leads on every measure: 20.50% precision, 90.95% of value and 20 of 70 terminal frauds.

So the recommendation depends on the team. With 10 or 25 reviews a day, rank by amount. With 50 or more, the model with terminal history finds more fraud for about the same value.

## 4. A whole population metric can disagree with the queue

Average precision over all 15,169 evaluation payments is 0.565 for the customer model and 0.507 with terminal history added. Judged that way the second model looks worse. Judged on the 50 payments a day that a team can review, it is better. The comparison is made at the capacity cutoff because that is the decision the ranking supports.

## Limits

* The data is synthetic. One scenario is defined by amount alone, which favors the amount ranking, and the pool of 500 customer profiles affects the fraud mix.
* Days 30 to 45 were inspected while the study was built, so the model comparison is a development result and not a holdout estimate.
* The terminal result rests on 70 fraud payments in 16 days. It has no uncertainty estimate yet.
* The study measures fraudulent value placed in the queue. It does not observe savings, payment interventions or verification outcomes.
* The SQL assumes a fixed seven day label delay and events that arrive on time, in whole seconds.
* The model probabilities are not calibrated. Only the rankings are compared.

## Next steps

1. Test one more feature, whether the customer has used the terminal in the previous 30 days, with a boundary test before it is used.
2. Run the frozen design once on the 183 day sample with 5,000 customer profiles, with a calibration block and paired uncertainty on the final dates.
3. Add a calibrated verification policy and a scoring API.
