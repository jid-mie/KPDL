"""Hiển thị tiến độ và điểm dự báo của các script Role 3."""

from math import isfinite


def step(number, total, title):
    print(f"\n[{number}/{total}] {title}", flush=True)


def show_scores(title, scores):
    print(f"\n{title}")
    width = max(len("Phương pháp"), *(len(name) for name in scores))
    print(f"{'Phương pháp':<{width}}  {'MAE':>9}  {'RMSE':>9}  {'WAPE':>9}  {'R²':>9}")
    for name, values in scores.items():
        wape = values["WAPE"]
        percentage = f"{wape:.2%}" if wape is not None and isfinite(wape) else "—"
        print(f"{name:<{width}}  {values['MAE']:9.3f}  {values['RMSE']:9.3f}  "
              f"{percentage:>9}  {values['R2']:9.3f}")
