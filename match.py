from pathlib import Path
import pandas as pd

script_dir = Path(__file__).resolve().parent
pos_path = script_dir / "pos.csv"
inv_path = script_dir / "invoices.csv"
rec_path = script_dir / "receipts.csv"

pos = pd.read_csv(pos_path)  #Loads the POS file
inv = pd.read_csv(inv_path)   #Loads the Invoice file
rcpt = pd.read_csv(rec_path)   #loads the rcpt file

TOL = 0.01   #used to define the price tolerance

inv["row_id"] = inv.index
merged = pos.merge(inv, on="po_number", how="outer", suffixes=("_po", "_inv"), indicator=True)     # join POs and invoices on po_number; keep all rows from both       
no_po      = merged[merged["_merge"] == "right_only"]   # inv that have no POs match
not_billed = merged[merged["_merge"] == "left_only"]    # po that have no INVs match
both       = merged[merged["_merge"] == "both"]     # PO that have matching INVs
missing = merged[merged["_merge"] != "both"]      # no match in INV and PO files
price_diff = both[(both["unit_price_po"] - both["unit_price_inv"]).abs() > TOL]   # catches Po price nd INV prices that differ more than allowed tolerance
no_receipt = both[~both["po_number"].isin(rcpt["po_number"])]   # where PO is not in RCPT file
rcpt_sum = rcpt.groupby("po_number", as_index=False)["qty_received"].sum() # groups rcpt entries by PO number
vendor_diff = both[both["vendor_po"] != both["vendor_inv"]]   # invoice vendor is not the PO vendor
bad_ids = set(no_po["row_id"].dropna()) | set(vendor_diff["row_id"].dropna())   # invoices already bad
inv_clean = inv[~inv["row_id"].isin(bad_ids)].drop_duplicates(subset=["vendor", "invoice_number"])   # good invoices, 1 copy each
billed_sum = inv_clean.groupby("po_number", as_index=False)["qty_billed"].sum()   # total qty billed per PO
qty_check = billed_sum.merge(rcpt_sum, on="po_number", how="left") #loads quantity to check on next line
qty_diff = qty_check[qty_check["qty_billed"] > qty_check["qty_received"]]  #checks to seee if whats billed and received is different
dupes = inv[inv.duplicated(subset=["vendor", "invoice_number"], keep="first")]

print("BAD IDS:", bad_ids)
print(billed_sum)
print("PRICE DIFF:\n", price_diff)
print(no_receipt)
print(rcpt_sum)
if not missing.empty:
    print(missing)
else:
    print("POs in POS and INV match")
print("INVOICES PER PO:\n", merged["po_number"].value_counts())
print("QTY DIFF:\n", qty_diff)
print("DUPLICATE INVOICES:\n", dupes)
print("PO-1004 INVOICES:\n", merged[merged["po_number"] == "PO-1004"][["invoice_number", "invoice_date", "qty_billed", "invoice_total"]])
print("VENDOR DIFF:\n", vendor_diff[["po_number", "vendor_po", "invoice_number", "vendor_inv"]])


# ... your checks stay here, with the 2 fixes:
dupes = inv[inv.duplicated(subset=["vendor", "invoice_number"], keep="first")]
qty_diff = qty_check[qty_check["qty_billed"] > qty_check["qty_received"]]
bad_ids = set(no_po["row_id"].dropna()) | set(vendor_diff["row_id"].dropna())
inv_clean = inv[~inv["row_id"].isin(bad_ids)].drop_duplicates(subset=["vendor", "invoice_number"])

reasons = {i: [] for i in inv.index}

def flag(df, reason):
    for rid in df["row_id"].dropna().astype(int).unique():
        reasons[rid].append(reason)

flag(no_po, "NO PO")
flag(dupes, "DUPLICATE")
flag(price_diff, "PRICE")
flag(no_receipt, "NO RECEIPT")
flag(vendor_diff, "VENDOR")
flag(inv[inv["po_number"].isin(qty_diff["po_number"])], "QTY")

inv["reasons"] = inv["row_id"].map(lambda r: ", ".join(reasons[r]))
inv["status"] = inv["reasons"].map(lambda r: "HOLD" if r else "OK")

print(inv[["invoice_number", "vendor", "po_number", "status", "reasons"]])
print("HELD:", (inv["status"] == "HOLD").sum(), "of", len(inv))
