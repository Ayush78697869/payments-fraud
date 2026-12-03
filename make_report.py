"""Rebuild the tables and charts in results/. Install requirements.txt first.

Run with: python make_report.py
"""
import contextlib
import io
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import PathPatch
from matplotlib.path import Path as Outline
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import baseline

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
CAPACITIES = [10, 25, 50, 100]
POLICIES = {"amount_minor": "Amount", "customer_model": "Customer behavior",
            "plus_terminal": "Customer and terminal history"}
SCENARIOS = {1: "Large amount rule", 2: "Compromised terminal", 3: "Customer amount shift"}
THEMES = {
    "light": dict(surface="#ffffff", ink="#191919", muted="#666666", grid="#e7e7e7", axis="#c2c2c2",
                  series=["#257de0", "#f47230", "#00b894"], context="#b5b5b5"),
    "dark": dict(surface="#0d1117", ink="#efefef", muted="#9c9c9c", grid="#303030", axis="#474747",
                 series=["#338ced", "#e76624", "#00a888"], context="#6e6e6e"),
}
WIDTH = 8.3  # inches. Charts are drawn for 830 px and saved at twice that.
INSTALLED = {font.name for font in font_manager.fontManager.ttflist}
FONT = next((f for f in ("Inter", "Helvetica Neue", "Arial") if f in INSTALLED), "DejaVu Sans")


def baseline_tables():
    """Run the SQL baseline at every capacity and read back what it wrote."""
    rows = []
    for k in CAPACITIES:
        with contextlib.redirect_stdout(io.StringIO()):
            baseline.run(k)
        rows.append(pd.read_csv(ROOT / "outputs" / f"k{k}" / "metrics.csv").assign(k=k))
    by_k = pd.concat(rows, ignore_index=True)
    by_k = by_k[["k", "policy", "reviews", "confirmed", "precision_pct",
                 "count_recall_pct", "value_capture_pct"]]
    db = sqlite3.connect(ROOT / "outputs" / "k50" / "demo.sqlite")
    scenarios = pd.read_sql_query("""
        SELECT o.scenario_id, COUNT(*) AS total, COUNT(q.payment_id) AS queued
        FROM outcomes o
        LEFT JOIN queue q ON q.payment_id = o.payment_id AND q.policy = 'amount'
        WHERE o.scenario_id > 0 GROUP BY o.scenario_id ORDER BY o.scenario_id""", db)
    history = pd.read_sql_query(baseline.sql("04_history.sql"), db)
    db.close()
    scenarios.insert(1, "scenario", scenarios.scenario_id.map(SCENARIOS))
    scenarios["queued_pct"] = (100 * scenarios.queued / scenarios.total).round(2)
    return by_k, scenarios, history


def model_table(df):
    """Same features, split and ranking as 02_first_model.ipynb, at every capacity."""
    df["day_i"] = (df.event_s // 86400) - (df.event_s.min() // 86400) + 1
    df["log_amount"] = np.log1p(df.amount_minor / 100)
    df["no_history"] = (df.n7 == 0).astype(int)
    prior_mean = df.spend7 / df.n7.replace(0, np.nan)
    df["log_ratio"] = np.log(df.amount_minor / prior_mean).fillna(0)
    df["terminal_risk"] = df.term_fraud / (df.term_mature + 10)
    train, later = df[df.day_i <= 22], df[df.day_i >= 30].copy()
    base = ["log_amount", "n7", "no_history", "log_ratio"]
    for name, cols in [("customer_model", base),
                       ("plus_terminal", base + ["term_mature", "terminal_risk"])]:
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        later[name] = model.fit(train[cols], train.is_fraud).predict_proba(later[cols])[:, 1]
    total_value = (later.is_fraud * later.amount_minor).sum()
    rows = []
    for k in CAPACITIES:
        for score in POLICIES:
            ordered = later.sort_values([score, "payment_id"], ascending=[False, True])
            picked = ordered.groupby("day").head(k)
            hit_value = (picked.is_fraud * picked.amount_minor).sum()
            rows.append(dict(
                k=k, policy=score, reviews=len(picked), confirmed=int(picked.is_fraud.sum()),
                precision_pct=round(100 * picked.is_fraud.mean(), 2),
                count_recall_pct=round(100 * picked.is_fraud.sum() / later.is_fraud.sum(), 2),
                value_capture_pct=round(100 * hit_value / total_value, 2),
                terminal_hits=int((picked.scenario_id == 2).sum()),
                terminal_cases=int((later.scenario_id == 2).sum())))
    return pd.DataFrame(rows)


def canvas(theme, height, title, subtitle):
    t = THEMES[theme]
    plt.rcParams["font.family"] = FONT
    fig = plt.figure(figsize=(WIDTH, height), dpi=200, facecolor=t["surface"])
    fig.text(0.035, 1 - 0.30 / height, title, fontsize=12, fontweight="bold", color=t["ink"])
    fig.text(0.035, 1 - 0.53 / height, subtitle, fontsize=9, color=t["muted"])
    return fig, t


def panel(fig, t, rect, title=None, grid="x"):
    ax = fig.add_axes(rect, facecolor=t["surface"])
    for side in ax.spines:
        ax.spines[side].set_visible(False)
    base = "left" if grid == "x" else "bottom"
    ax.spines[base].set_visible(True)
    ax.spines[base].set_color(t["axis"])
    ax.spines[base].set_linewidth(0.75)
    ax.tick_params(length=0, colors=t["muted"], labelsize=8.5, pad=5)
    ax.grid(axis=grid, color=t["grid"], linewidth=0.75)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, loc="left", fontsize=9, fontweight="bold", color=t["ink"], pad=9)
    return ax


def hbar(ax, y, width, color, thick=0.22, radius=0.04):
    """A bar that is square at the baseline and rounded at the data end. Sizes in inches."""
    if width <= 0:
        return
    fig_w, fig_h = ax.figure.get_size_inches()
    box = ax.get_position()
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    ux = box.width * fig_w / (x1 - x0)
    uy = box.height * fig_h / abs(y1 - y0)
    h, ry, rx, c = thick / uy, radius / uy, min(radius / ux, width), 0.5523
    lo, hi = y - h / 2, y + h / 2
    points = [(0, lo), (width - rx, lo),
              (width - rx + c * rx, lo), (width, lo + ry - c * ry), (width, lo + ry),
              (width, hi - ry),
              (width, hi - ry + c * ry), (width - rx + c * rx, hi), (width - rx, hi),
              (0, hi), (0, lo)]
    codes = [Outline.MOVETO, Outline.LINETO] + [Outline.CURVE4] * 3 + [Outline.LINETO] \
        + [Outline.CURVE4] * 3 + [Outline.LINETO, Outline.CLOSEPOLY]
    ax.add_patch(PathPatch(Outline(points, codes), facecolor=color, edgecolor="none"))


def label(ax, t, text, x, y):
    """Value at the tip of a bar, on a patch of surface so no gridline runs through it."""
    ax.annotate(text, (x, y), xytext=(7, 0), textcoords="offset points", va="center", fontsize=9,
                color=t["ink"], bbox=dict(boxstyle="square,pad=0.2", facecolor=t["surface"],
                                          edgecolor="none"))


def line(ax, t, x, y, color):
    ax.plot(x, y, color=color, linewidth=1.5, solid_capstyle="round", solid_joinstyle="round",
            marker="o", markersize=6.5, markeredgecolor=t["surface"], markeredgewidth=1.4,
            clip_on=False, zorder=3)


def legend(fig, t, names, colors, height):
    keys = [Line2D([], [], color=c, linewidth=1.5, marker="o", markersize=5.5,
                   markeredgecolor=t["surface"], markeredgewidth=1.1) for c in colors]
    fig.legend(keys, names, loc="upper left", bbox_to_anchor=(0.028, 1 - 0.62 / height),
               ncol=len(names), frameon=False, fontsize=8.5, labelcolor=t["muted"],
               handlelength=1.7, handletextpad=0.5, columnspacing=1.8)


def chart_blind_spot(scenarios, theme):
    fig, t = canvas(theme, 2.35, "Ranking by amount misses terminal fraud",
                    "Share of each fraud type that reached the queue. Amount ranking, "
                    "50 reviews a day, all 45 days.")
    ax = panel(fig, t, [0.255, 0.16, 0.71, 0.50])
    rows = scenarios.sort_values("queued_pct", ascending=False).reset_index(drop=True)
    ax.set_xlim(0, 128)
    ax.set_ylim(len(rows) - 0.5, -0.5)
    ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.set_yticks(range(len(rows)), rows.scenario, color=t["ink"], fontsize=9)
    for i, row in rows.iterrows():
        hbar(ax, i, row.queued_pct, t["series"][0])
        share = f"{row.queued_pct:.2f}".rstrip("0").rstrip(".")
        label(ax, t, f"{row.queued:,} of {row.total:,}  ({share}%)", row.queued_pct, i)
    return fig


def chart_capacity(by_k, theme):
    fig, t = canvas(theme, 3.55, "More reviews find more value, at falling precision",
                    "SQL baseline on all 45 days. Each point is a daily review capacity of "
                    "10, 25, 50 or 100.")
    legend(fig, t, ["Largest amounts first", "Random order"], [t["series"][0], t["context"]], 3.55)
    for j, (column, title) in enumerate([("value_capture_pct", "Fraudulent value queued"),
                                        ("precision_pct", "Precision of the queue")]):
        ax = panel(fig, t, [0.075 + j * 0.49, 0.155, 0.40, 0.49], title, grid="y")
        ax.set_xlim(0, 108)
        ax.set_ylim(0, 100)
        ax.set_xticks(CAPACITIES)
        ax.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
        ax.set_xlabel("Reviews per day", fontsize=8.5, color=t["muted"], labelpad=6)
        for policy, color in [("random", t["context"]), ("amount", t["series"][0])]:
            part = by_k[by_k.policy == policy]
            line(ax, t, part.k, part[column], color)
            if policy == "amount":
                side = (7, -12) if column == "value_capture_pct" else (7, 5)
                for k, value in zip(part.k, part[column]):
                    last = k == CAPACITIES[-1]
                    ax.annotate(f"{value:.1f}%", (k, value), xytext=(0, 8) if last else side,
                                ha="center" if last else "left", textcoords="offset points",
                                fontsize=8.5, color=t["ink"])
    return fig


def chart_models(models, theme):
    fig, t = canvas(theme, 2.6, "Terminal history finds fraud the other two rankings miss",
                    "Same 16 later days and the same 800 reviews for each ranking "
                    "(50 a day, days 30 to 45).")
    rows = models[models.k == 50].reset_index(drop=True)
    cases = int(rows.terminal_cases.iloc[0])
    specs = [("precision_pct", "Precision", 52, [0, 20, 40], "{:.2f}%", "{}%"),
             ("value_capture_pct", "Fraudulent value queued", 135, [0, 50, 100], "{:.2f}%", "{}%"),
             ("terminal_hits", "Terminal frauds queued", 94, [0, 35, 70], "{:.0f} of " + str(cases), "{}")]
    for j, (column, title, limit, ticks, fmt, tick_fmt) in enumerate(specs):
        ax = panel(fig, t, [0.275 + j * 0.245, 0.15, 0.20, 0.49], title)
        ax.set_xlim(0, limit)
        ax.set_ylim(len(rows) - 0.5, -0.5)
        ax.set_xticks(ticks, [tick_fmt.format(v) for v in ticks])
        ax.set_yticks(range(len(rows)), [POLICIES[p] for p in rows.policy] if j == 0 else [""] * len(rows),
                      color=t["ink"], fontsize=9)
        for i, value in enumerate(rows[column]):
            hbar(ax, i, value, t["series"][i])
            label(ax, t, fmt.format(value), value, i)
    return fig


def chart_frontier(models, theme):
    fig, t = canvas(theme, 3.55, "Terminal history pays off once the queue is large enough",
                    "Days 30 to 45. Each point is a daily review capacity of 10, 25, 50 or 100.")
    legend(fig, t, list(POLICIES.values()), t["series"], 3.55)
    cases = int(models.terminal_cases.iloc[0])
    specs = [("value_capture_pct", "Fraudulent value queued", (50, 95), [50, 60, 70, 80, 90], "{}%"),
             ("terminal_hits", f"Terminal frauds queued, of {cases}", (0, 24), [0, 6, 12, 18, 24], "{}")]
    for j, (column, title, limits, ticks, tick_fmt) in enumerate(specs):
        ax = panel(fig, t, [0.075 + j * 0.49, 0.155, 0.40, 0.49], title, grid="y")
        ax.set_xlim(0, 108)
        ax.set_ylim(*limits)
        ax.set_xticks(CAPACITIES)
        ax.set_yticks(ticks, [tick_fmt.format(v) for v in ticks])
        ax.set_xlabel("Reviews per day", fontsize=8.5, color=t["muted"], labelpad=6)
        for policy, color in zip(POLICIES, t["series"]):
            part = models[models.policy == policy]
            line(ax, t, part.k, part[column], color)
        if column == "terminal_hits":
            best = models[models.policy == "plus_terminal"]
            for k, value in zip(best.k, best[column]):
                ax.annotate(f"{value}", (k, value), xytext=(0, 8), ha="center",
                            textcoords="offset points", fontsize=8.5, color=t["ink"])
    return fig


def main():
    OUT.mkdir(exist_ok=True)
    by_k, scenarios, history = baseline_tables()
    models = model_table(history)
    by_k.to_csv(OUT / "baseline_by_capacity.csv", index=False)
    scenarios.to_csv(OUT / "amount_queue_by_scenario.csv", index=False)
    models.to_csv(OUT / "model_comparison.csv", index=False)
    charts = {"blind_spot": (chart_blind_spot, scenarios), "capacity": (chart_capacity, by_k),
              "model_comparison": (chart_models, models), "frontier": (chart_frontier, models)}
    for name, (draw, table) in charts.items():
        for theme in THEMES:
            fig = draw(table, theme)
            fig.savefig(OUT / f"{name}_{theme}.png", facecolor=fig.get_facecolor())
            plt.close(fig)
    print(models[models.k == 50].to_string(index=False))
    print(f"Wrote 3 tables and {2 * len(charts)} charts to {OUT}")


if __name__ == "__main__":
    main()
