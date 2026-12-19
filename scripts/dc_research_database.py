"""Build an ignored local index of already downloaded public DC records."""
import collections,json,pathlib,sqlite3
ROOT=pathlib.Path(__file__).resolve().parents[1];P=ROOT/'data/raw/new/history';OUT=P/'research.sqlite'
def main():
 db=sqlite3.connect(OUT);db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=NORMAL')
 if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='payments'").fetchone():
  rows=json.load(open(P/'streetcar-payments-by-contract.json'))['results'];keys=list(rows[0]);db.execute('CREATE TABLE payments ('+','.join(k+' TEXT' for k in keys)+')');db.executemany('INSERT INTO payments VALUES ('+','.join('?' for _ in keys)+')',([r.get(k) for k in keys] for r in rows));
  for col in ['vendorName','poNumber','voucherNumber','id']:db.execute('CREATE INDEX payments_'+col+' ON payments('+col+')')
  db.commit();print('payments',len(rows),flush=True)
 coverage=json.load(open(P/'pass-coverage.json'))['years'];expected=sum(r['cached_source_rows'] for r in coverage)
 exists=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='purchase_rows'").fetchone()
 if not exists or db.execute('SELECT COUNT(*) FROM purchase_rows').fetchone()[0]!=expected:
  db.execute('DROP TABLE IF EXISTS purchase_rows');keys=None;count=0
  for entry in coverage:
   rows=json.load(open(ROOT/entry['raw_file']))
   if not rows:continue
   if keys is None:
    keys=list(rows[0]);db.execute('CREATE TABLE purchase_rows ('+','.join('"'+k+'" TEXT' for k in keys)+')')
   db.executemany('INSERT INTO purchase_rows VALUES ('+','.join('?' for _ in keys)+')',([None if r.get(k) is None else str(r[k]) for k in keys] for r in rows));count+=len(rows)
  assert count==expected,(count,expected)
  for col in ['PONUMBER','SUPPLIER','CONTRACTNUMBER']:db.execute('CREATE INDEX purchase_'+col+' ON purchase_rows('+col+')')
  db.commit();print('purchase rows',count,flush=True)
 print('database',OUT)
if __name__=='__main__':main()
