def simulate_alert(title: str, message: str):
    """
    No SMTP/OAuth. Demo-safe:
    - prints to terminal
    - also usable by UI via flash in routes (already done)
    """
    try:
        print("\n" + "=" * 72)
        print(f"[ALERT SIMULATION] {title}")
        print(message)
        print("=" * 72 + "\n")
    except Exception:
        pass