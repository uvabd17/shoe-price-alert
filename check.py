"""Checks Tata CLiQ prices for one size and writes alert.md when something changed."""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = ("https://www.tatacliq.com/marketplacewebservices/v2/mpl/products/"
       "productDetails/{}?isPwa=true&isMDE=true")
STATE, HISTORY, ALERT = Path("state.json"), Path("history.csv"), Path("alert.md")


def fetch(code):
    request = urllib.request.Request(API.format(code), headers={"User-Agent": "price-check/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except OSError:
            if attempt == 2:
                raise
            time.sleep(10)


def read(data, shoe):
    """Return (price, in_stock), refusing a page that is for another size."""
    for option in data["variantOptions"]:
        link = option["sizelink"]
        if link["productCode"].lower() == shoe["code"]:
            if link["size"].split("-")[-1] != shoe["size"]:
                raise ValueError(f"page is for size {link['size']}")
            in_stock = bool(link["isAvailable"])
            price = (data.get("winningSellerPrice") or {}).get("value")
            if in_stock and not price:
                raise ValueError("no price on the page")
            return (int(price) if price else None), in_stock
    raise ValueError("size not found on the page")


def compare(shoe, old, price, in_stock):
    """Return (message or None, lowest price already alerted)."""
    alerted = old.get("alerted")
    if not in_stock:
        return ("SOLD OUT" if old.get("in_stock") else None), alerted
    if price <= shoe["target"]:
        if alerted is None or price < alerted:
            return f"Rs {price:,}, at or below your target of Rs {shoe['target']:,}. BUY", price
    else:
        alerted = None
    if old.get("in_stock") is False:
        return f"BACK IN STOCK at Rs {price:,}", alerted
    return None, alerted


def main():
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M")
    ALERT.unlink(missing_ok=True)
    messages, rows, failed = [], [], False
    for shoe in json.loads(Path("shoes.json").read_text()):
        time.sleep(1)
        try:
            price, in_stock = read(fetch(shoe["code"]), shoe)
        except (OSError, ValueError, KeyError) as error:
            print(f"FAILED {shoe['name']}: {error}")
            failed = True
            continue
        print(f"{shoe['name']}, UK {shoe['size']}: Rs {price}, {'in stock' if in_stock else 'sold out'}")
        message, alerted = compare(shoe, state.get(shoe["code"], {}), price, in_stock)
        if message:
            messages.append(f"- **{shoe['name']}, UK {shoe['size']}:** {message}. "
                            f"[Open](https://www.tatacliq.com/p-{shoe['code']})")
        state[shoe["code"]] = {"price": price, "in_stock": in_stock, "alerted": alerted}
        rows.append(f'{now},"{shoe["name"]}",{price or ""},{in_stock}\n')
    if os.environ.get("TEST_ALERT") == "true":
        messages.append("- This is a test alert. If you got an email, alerts work.")
    STATE.write_text(json.dumps(state, indent=2) + "\n")
    if not HISTORY.exists():
        HISTORY.write_text("time_ist,shoe,price,in_stock\n")
    with HISTORY.open("a") as file:
        file.writelines(rows)
    if messages:
        ALERT.write_text("\n".join(messages) + "\n")
    Path("failed").write_text("1") if failed else Path("failed").unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
