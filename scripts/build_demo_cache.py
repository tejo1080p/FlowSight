"""Run the 6 example questions through the live agent and save full answers to `answer_cache`.

The demo then works even if the free LLM quota is exhausted. Usage: python -m scripts.build_demo_cache
"""

from app.services.ask_service import EXAMPLE_QUESTIONS, ask, save_cached_payload


def main() -> None:
    for q in EXAMPLE_QUESTIONS:
        p = ask(q, use_cache=False)
        ok = bool(p.get("rows")) and not p.get("error")
        if ok:
            save_cached_payload(q, p)
        print(
            f"{'saved ' if ok else 'FAILED'} {len(p.get('rows', [])):>3} rows  {p.get('total_ms', 0) / 1000:5.1f}s  "
            f"chart={(p.get('chart') or {}).get('type')}  {q}"
        )


if __name__ == "__main__":
    main()
