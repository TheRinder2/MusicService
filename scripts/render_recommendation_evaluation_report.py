from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter
from concurrent.futures import ThreadPoolExecutor, as_completed

import httpx
import plotly.graph_objects as go
from plotly.subplots import make_subplots


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT_DIR / "artifacts" / "recommendation_evaluation"


def load_payload(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"Не найден {path}. Сначала запустите scripts/evaluate_recommendations.py.")
    return json.loads(path.read_text(encoding="utf-8"))


def mode_rows(payload: dict) -> dict[str, dict]:
    rows = {}
    for row in payload.get("per_mode", []):
        combined = {key: value for key, value in row.items() if key != "mode_metrics"}
        combined.update(row.get("mode_metrics") or {})
        rows[row["target"]] = combined
    return rows


def recommendation_quality_rows(payload: dict) -> list[dict]:
    rows = mode_rows(payload)
    config = [
        ("calm", "Спокойная", "avg_calmScore", "catalog_avg_calmScore"),
        ("energetic", "Бодрая", "avg_energeticScore", "catalog_avg_energeticScore"),
        ("focus", "Фокус", "avg_focusScore", "catalog_avg_focusScore"),
        ("discovery", "Открытия", "new_artist_rate_at_k", "baseline_new_artist_rate_at_k"),
        ("familiar", "Знакомое рядом", "avg_profile_similarity", "baseline_avg_profile_similarity"),
    ]
    result = []
    for target, label, metric, baseline_metric in config:
        row = rows.get(target, {})
        value = row.get(metric)
        if value is None:
            continue
        result.append(
            {
                "target": target,
                "label": label,
                "value": float(value),
                "baseline": float(row[baseline_metric]) if baseline_metric and row.get(baseline_metric) is not None else 0.0,
            }
        )
    return result


def style_figure(fig: go.Figure) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        font={"family": "Inter, Arial, sans-serif", "size": 18, "color": "#243b53"},
        paper_bgcolor="#fffdf9",
        plot_bgcolor="#fffdf9",
        margin={"l": 80, "r": 40, "t": 125, "b": 80},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "left", "x": 0},
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(gridcolor="#e8eef5", zeroline=False)
    return fig


def write_png(fig: go.Figure, output_dir: Path, filename: str, *, width: int = 1400, height: int = 820) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    style_figure(fig).write_image(output_dir / filename, width=width, height=height, scale=2)


def render_recommendation_quality(payload: dict, output_dir: Path) -> None:
    rows = recommendation_quality_rows(payload)
    if not rows:
        raise SystemExit("В summary.json нет данных для графика качества рекомендаций.")
    labels = [row["label"].replace("\n", "<br>") for row in rows]
    values = [row["value"] for row in rows]
    baselines = [row["baseline"] for row in rows]
    deltas = [value - baseline for value, baseline in zip(values, baselines)]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=labels,
            y=baselines,
            name="Базовый уровень",
            marker_color="#C8CED6",
            text=[f"{value:.2f}" for value in baselines],
            textposition="outside",
            cliponaxis=False,
        )
    )
    fig.add_trace(
        go.Bar(
            x=labels,
            y=values,
            name="BeatQuest top-10",
            marker_color=["#78A083", "#D68C45", "#5E6472", "#3E7CB1", "#7B68A6"],
            text=[f"{value:.2f}" for value in values],
            textposition="outside",
            cliponaxis=False,
        )
    )
    for index, delta in enumerate(deltas):
        y = min(1.08, max(values[index], baselines[index]) + 0.06)
        fig.add_annotation(
            x=labels[index],
            y=y,
            text=f"{delta:+.2f}",
            showarrow=False,
            font={"size": 16, "color": "#243b53"},
            bgcolor="#fff8e8",
            bordercolor="#e2d8c8",
            borderwidth=1,
            borderpad=4,
        )
    fig.update_layout(
        title={
            "text": "Оценка качества рекомендаций BeatQuest<br><sup>Контролируемые профили, top-10. Подпись +N показывает выигрыш BeatQuest относительно baseline.</sup>",
            "x": 0.02,
            "xanchor": "left",
        },
        barmode="group",
        yaxis_title="Значение метрики, 0-1",
        xaxis_title="Проверяемый показатель",
        yaxis_range=[0, 1.12],
        annotations=list(fig.layout.annotations),
    )
    write_png(fig, output_dir, "recommendation_quality.png", width=1500, height=860)


def timed_get(client: httpx.Client, base_url: str, path: str, headers: dict[str, str] | None = None) -> dict:
    started = perf_counter()
    try:
        response = client.get(f"{base_url.rstrip('/')}{path}", headers=headers)
        ok = 200 <= response.status_code < 400
    except Exception:
        ok = False
    elapsed_ms = (perf_counter() - started) * 1000
    return {"ok": ok, "elapsedMs": elapsed_ms}


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))
    return ordered[index]


def auth_context(base_url: str) -> tuple[dict[str, str], int]:
    with httpx.Client(timeout=20.0) as client:
        try:
            response = client.post(f"{base_url.rstrip('/')}/users/auth/dev-login")
            response.raise_for_status()
            token = response.json().get("accessToken")
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            profile = client.get(f"{base_url.rstrip('/')}/users/me", headers=headers)
            profile.raise_for_status()
            return headers, int(profile.json().get("id") or 1)
        except Exception:
            return {}, 1


def probe_endpoint(base_url: str, path: str, samples: int, headers: dict[str, str] | None = None) -> dict:
    with httpx.Client(timeout=20.0) as client:
        timed_get(client, base_url, path, headers=headers)
        results = [timed_get(client, base_url, path, headers=headers) for _ in range(samples)]
    latencies = [item["elapsedMs"] for item in results]
    return {
        "successRate": sum(1 for item in results if item["ok"]) / len(results),
        "p50Ms": percentile(latencies, 0.50),
        "p95Ms": percentile(latencies, 0.95),
    }


def probe_throughput(base_url: str, path: str, concurrency: int, requests_per_level: int) -> dict:
    started = perf_counter()
    with httpx.Client(timeout=20.0) as client:
        with ThreadPoolExecutor(max_workers=concurrency) as executor:
            futures = [executor.submit(timed_get, client, base_url, path) for _ in range(requests_per_level)]
            results = [future.result() for future in as_completed(futures)]
    elapsed = max(perf_counter() - started, 0.001)
    return {
        "concurrency": concurrency,
        "requestsPerSecond": len(results) / elapsed,
        "successRate": sum(1 for item in results if item["ok"]) / len(results),
    }


def collect_system_metrics(base_url: str, samples: int = 8) -> dict:
    wave_headers, wave_user_id = auth_context(base_url)
    endpoints = [
        {"label": "Каталог", "path": "/music/tracks?limit=50"},
        {"label": "Главная", "path": "/music/home"},
        {"label": "Рекомендации", "path": "/recommendations/1"},
        {"label": "Волна", "path": f"/recommendations/{wave_user_id}/wave?mode=calm&limit=30&seed=42", "headers": wave_headers},
    ]
    endpoint_metrics = [
        {"label": endpoint["label"], **probe_endpoint(base_url, endpoint["path"], samples, endpoint.get("headers"))}
        for endpoint in endpoints
    ]
    throughput = [
        probe_throughput(base_url, "/music/tracks?limit=50", concurrency, requests_per_level=24)
        for concurrency in [1, 2, 4, 8, 16, 24, 32]
    ]
    return {
        "baseUrl": base_url,
        "endpoints": endpoint_metrics,
        "throughput": throughput,
    }


def render_system_quality(system_metrics: dict, output_dir: Path) -> None:
    endpoints = system_metrics["endpoints"]
    throughput = system_metrics["throughput"]
    fig = make_subplots(
        rows=1,
        cols=3,
        subplot_titles=("Время ответа p50/p95", "Успешность запросов", "Масштабирование чтения каталога"),
        specs=[[{"type": "bar"}, {"type": "bar"}, {"type": "scatter"}]],
    )
    endpoint_labels = [item["label"] for item in endpoints]
    fig.add_trace(
        go.Bar(
            x=endpoint_labels,
            y=[item.get("p50Ms", 0.0) for item in endpoints],
            marker_color="#8FB8DE",
            text=[f"{item.get('p50Ms', 0.0):.0f} мс" for item in endpoints],
            textposition="outside",
            name="p50, мс",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=endpoint_labels,
            y=[item["p95Ms"] for item in endpoints],
            marker_color="#3E7CB1",
            text=[f"{item['p95Ms']:.0f} мс" for item in endpoints],
            textposition="outside",
            name="p95, мс",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=endpoint_labels,
            y=[item["successRate"] * 100 for item in endpoints],
            marker_color="#78A083",
            text=[f"{item['successRate'] * 100:.0f}%" for item in endpoints],
            textposition="outside",
            name="Успешность, %",
        ),
        row=1,
        col=2,
    )
    fig.add_trace(
        go.Scatter(
            x=[item["concurrency"] for item in throughput],
            y=[item["requestsPerSecond"] for item in throughput],
            mode="lines+markers+text",
            marker={"size": 12, "color": "#D68C45"},
            line={"width": 4, "color": "#D68C45"},
            text=[f"{item['requestsPerSecond']:.1f}" for item in throughput],
            textposition="top center",
            name="Запросов/сек",
        ),
        row=1,
        col=3,
    )
    fig.update_layout(
        title={
            "text": "Оценка производительности, отказоустойчивости и масштабируемости<br><sup>HTTP-пробы через API Gateway. Для масштабирования показана параллельность до 32 запросов.</sup>",
            "x": 0.02,
            "xanchor": "left",
        },
        showlegend=True,
        annotations=list(fig.layout.annotations),
    )
    fig.update_yaxes(title_text="мс", row=1, col=1)
    fig.update_yaxes(title_text="%", range=[0, 110], row=1, col=2)
    fig.update_yaxes(title_text="запросов/сек", row=1, col=3)
    fig.update_xaxes(title_text="Сервисный сценарий", row=1, col=1)
    fig.update_xaxes(title_text="Сервисный сценарий", row=1, col=2)
    fig.update_xaxes(title_text="Параллельность", row=1, col=3)
    write_png(fig, output_dir, "system_quality.png", width=1600, height=820)


def build_report(output_dir: Path, base_url: str, skip_system_probe: bool) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = load_payload(output_dir / "summary.json")

    render_recommendation_quality(payload, output_dir)
    system_metrics_path = output_dir / "system_metrics.json"
    if skip_system_probe:
        if not system_metrics_path.exists():
            raise SystemExit(f"Не найден {system_metrics_path}. Запустите renderer без --skip-system-probe.")
        system_metrics = json.loads(system_metrics_path.read_text(encoding="utf-8"))
    else:
        system_metrics = collect_system_metrics(base_url)
        system_metrics_path.write_text(json.dumps(system_metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    render_system_quality(system_metrics, output_dir)
    print(f"Saved recommendation_quality.png and system_quality.png to {output_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render BeatQuest diploma evaluation graphs.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--base-url", default="http://localhost/api")
    parser.add_argument("--skip-system-probe", action="store_true")
    args = parser.parse_args()
    build_report(args.output_dir, args.base_url, args.skip_system_probe)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
