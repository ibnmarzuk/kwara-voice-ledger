import argparse, os
from . import db, extract

def main():
    p = argparse.ArgumentParser(prog="ledger")
    p.add_argument("text", nargs="?")
    p.add_argument("--report", action="store_true")
    p.add_argument("--db", default=os.environ.get("LEDGER_DB", "ledger.db"))
    a = p.parse_args()
    con = db.connect(a.db)
    if a.text:
        for e in extract.extract(a.text):
            try:
                db.add_event(con, e); print("recorded:", e)
            except ValueError as err:
                print(f"skipped {e}: {err}  (ask the trader to clarify)")
    if a.report or not a.text:
        print(db.report(con))

main()
