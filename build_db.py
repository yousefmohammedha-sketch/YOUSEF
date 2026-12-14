import sqlite3
import pandas as pd

EXCEL_FILE = "Updated MDxlsx.xlsx"
SHEET_NAME = "sheet"
DB_FILE = "subscriptions.db"


def main():
    df = pd.read_excel(EXCEL_FILE, sheet_name=SHEET_NAME)
    df["sub_no"] = (
        df["Subscription No"]
        .astype(str)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )
    df = df.dropna(subset=["sub_no", "Latitude", "Longitude"]).drop_duplicates(
        subset=["sub_no"], keep="last"
    )

    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS subscriptions")
    cur.execute("""
    CREATE TABLE subscriptions (
        subscription_no TEXT PRIMARY KEY,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL
    )
    """)
    cur.executemany(
        "INSERT INTO subscriptions (subscription_no, latitude, longitude) VALUES (?, ?, ?)",
        list(zip(df["sub_no"], df["Latitude"], df["Longitude"])),
    )
    cur.execute("CREATE INDEX idx_subscription_no ON subscriptions(subscription_no)")
    conn.commit()
    total = cur.execute("SELECT COUNT(*) FROM subscriptions").fetchone()[0]
    conn.close()
    print(f"Done! Saved {total} unique subscriptions into {DB_FILE}.")


if __name__ == "__main__":
    main()
