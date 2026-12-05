import argparse, os
from . import db, service

def main():
    p = argparse.ArgumentParser(prog="ledger")
    p.add_argument("text", nargs="?")
    p.add_argument("--report", action="store_true")
    p.add_argument("--db", default=os.environ.get("LEDGER_DB", "ledger.db"))
    a = p.parse_args()
    con = db.connect(a.db)
    if a.text:
        r = service.handle(con, a.text)
        for e in r["recorded"]: print("recorded:", e)
        for s in r["skipped"]: print("skipped:", s["event"], "-", s["reason"], "(ask the trader to clarify)")
    if a.report or not a.text:
        print(db.report(con))

main()
