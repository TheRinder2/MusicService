from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

import httpx


ROOT_DIR = Path(__file__).resolve().parents[1]
RECOMMENDATION_SERVICE_DIR = ROOT_DIR / "services" / "recommendation_service"
if str(RECOMMENDATION_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(RECOMMENDATION_SERVICE_DIR))

from evaluation import evaluate_recommendations, fixture_dataset  # noqa: E402


DEFAULT_OUTPUT_DIR = ROOT_DIR / "artifacts" / "recommendation_evaluation"


def parse_csv_ints(value: str) -> list[int]:
    return [int(item.strip()) for item in value.split(",") if item.strip()]


def parse_profiles(value: str) -> list[str] | None:
    if value == "all":
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


def api_get(client: httpx.Client, base_url: str, path: str, **kwargs) -> Any:
    response = client.get(f"{base_url.rstrip('/')}{path}", **kwargs)
    response.raise_for_status()
    return response.json()


def fetch_live_dataset(base_url: str, user_ids: list[int], track_limit: int) -> tuple[list[dict], dict[int, dict], dict[int, str]]:
    with httpx.Client(timeout=60.0) as client:
        tracks = api_get(client, base_url, "/music/tracks", params={"limit": track_limit})
        users = {
            user_id: api_get(client, base_url, f"/users/internal/users/{user_id}/signals")
            for user_id in user_ids
        }
    return tracks, users, {user_id: f"User {user_id}" for user_id in user_ids}


def write_outputs(payload, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "summary": payload.summary,
        "per_user": payload.per_user,
        "per_mode": payload.per_mode,
    }
    (output_dir / "summary.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate BeatQuest recommendations and Wave quality.")
    parser.add_argument("--base-url", default="http://localhost/api", help="API gateway base URL for live mode.")
    parser.add_argument("--mode", choices=["live", "fixture"], default="fixture")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--include-wave", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--profiles", default="all", help="Fixture profiles: all or comma-separated names.")
    parser.add_argument("--user-ids", default="1", help="Live mode user ids, comma-separated.")
    parser.add_argument("--track-limit", type=int, default=5000)
    args = parser.parse_args()

    if args.mode == "fixture":
        tracks, users, labels = fixture_dataset(parse_profiles(args.profiles))
    else:
        tracks, users, labels = fetch_live_dataset(args.base_url, parse_csv_ints(args.user_ids), args.track_limit)

    payload = evaluate_recommendations(
        tracks,
        users,
        top_k=args.top_k,
        seed=args.seed,
        include_wave=args.include_wave,
        source=args.mode,
        labels=labels,
    )
    write_outputs(payload, args.output_dir)
    print(f"Evaluated {payload.summary['evaluatedUsers']} users over {payload.summary['catalogSize']} tracks.")
    print(f"Saved summary.json to {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
