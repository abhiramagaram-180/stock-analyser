"""
zerodha_login.py - one-command daily login for Zerodha Kite Connect.

WHY THIS SCRIPT HAS TO EXIST
----------------------------
Kite access tokens expire at 6 AM IST every day. This is a SEBI regulatory
requirement, not a Zerodha setting, and there is no permanent or
service-account token available at any price. So using Zerodha as the price
provider means a human completes an interactive browser login once per day.

This script makes that as painless as possible:

    python zerodha_login.py

It prints a login URL, you open it and log in, Zerodha redirects you to
your registered redirect URL with `?request_token=...` in the address bar,
you paste that back in, and the resulting access token is cached in
.zerodha_session.json (gitignored) for the rest of the day. Every later
`manage_stocks.py` run picks it up automatically.

NOTHING HERE HAS BEEN RUN AGAINST A REAL ACCOUNT - there are no credentials
yet. It's written from the documented flow and is expected to need a
shakedown on first real use.
"""

import json
import sys
from datetime import datetime

from config import ZERODHA_API_KEY, ZERODHA_API_SECRET, ZERODHA_TOKEN_CACHE_PATH


def main():
    try:
        from kiteconnect import KiteConnect
    except ImportError:
        print(
            "The 'kiteconnect' package is not installed.\n"
            "Install it with:  pip install kiteconnect"
        )
        return 1

    if not ZERODHA_API_KEY or not ZERODHA_API_SECRET:
        print(
            "ZERODHA_API_KEY and ZERODHA_API_SECRET must both be set.\n\n"
            "1. Create a Kite Connect app at https://developers.kite.trade/\n"
            "2. Copy .env.example to .env\n"
            "3. Fill in the two values, then run this script again."
        )
        return 1

    kite = KiteConnect(api_key=ZERODHA_API_KEY)

    print("\nStep 1 - open this URL in your browser and log in:\n")
    print(f"    {kite.login_url()}\n")
    print(
        "Step 2 - after logging in you'll be redirected to your app's redirect URL.\n"
        "         Copy the `request_token=...` value out of the address bar.\n"
    )

    try:
        request_token = input("Paste the request_token here: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
        return 1

    if not request_token:
        print("No request_token entered - nothing to do.")
        return 1

    try:
        session = kite.generate_session(request_token, api_secret=ZERODHA_API_SECRET)
    except Exception as error:
        print(f"\nLogin failed: {error}")
        print(
            "Request tokens are single-use and expire within minutes - "
            "if in doubt, run this script again for a fresh one."
        )
        return 1

    access_token = session["access_token"]

    payload = {
        "access_token": access_token,
        # Stored so the provider can work out whether the token has passed
        # its 6 AM expiry without having to call the API to find out.
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "user_id": session.get("user_id"),
    }

    with open(ZERODHA_TOKEN_CACHE_PATH, "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)

    print(f"\nLogged in as {session.get('user_id')}.")
    print(f"Access token cached in {ZERODHA_TOKEN_CACHE_PATH.name} (valid until 6 AM tomorrow).")
    print("\nTo use Zerodha for price data, set this in your .env file:")
    print("    MARKET_DATA_PROVIDER=zerodha")
    return 0


if __name__ == "__main__":
    sys.exit(main())
