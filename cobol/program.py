#!/usr/bin/env python3
"""
Re-implementation of the COBOL BOOKFORUM program.
Reads from src/INPUT.DAT and updates data/*.DAT files accordingly.
Run from the cobol/ directory.
"""

import os

def read_fixed_records(path, record_len):
    """Read a file as fixed-length records. Returns list of strings."""
    if not os.path.exists(path):
        return []
    with open(path, 'rb') as f:
        data = f.read()
    records = []
    for i in range(0, len(data), record_len):
        chunk = data[i:i+record_len]
        if len(chunk) < record_len:
            # Pad short records with spaces (common COBOL behavior)
            chunk = chunk + b' ' * (record_len - len(chunk))
        records.append(chunk.decode('ascii', errors='replace'))
    return records

def write_fixed_records(path, records):
    """Write list of fixed-length record strings back to file."""
    with open(path, 'wb') as f:
        for rec in records:
            f.write(rec.encode('ascii'))

def main():
    # Record lengths
    ACCT_LEN = 34  # 4+20+10
    BOOK_LEN = 28  # 4+20+4
    TRANS_LEN = 22 # 4+10+4+4
    INPUT_LEN = 22 # 4+4+4+10

    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base_dir, 'data')
    src_dir = os.path.join(base_dir, 'src')

    input_path = os.path.join(src_dir, 'INPUT.DAT')
    acct_path = os.path.join(data_dir, 'ACCOUNTS.DAT')
    book_path = os.path.join(data_dir, 'BOOKS.DAT')
    trans_path = os.path.join(data_dir, 'TRANSACTIONS.DAT')

    # Read input
    input_records = read_fixed_records(input_path, INPUT_LEN)
    if not input_records:
        print("Error: Input file is empty")
        return

    rec = input_records[0]
    buyer_id = rec[0:4]
    seller_id = rec[4:8]
    book_id = rec[8:12]
    amount_str = rec[12:22].strip()
    try:
        amount = int(amount_str) if amount_str else 0
    except ValueError:
        amount = 0

    # Validate
    buyer_found = False
    seller_found = False
    book_found = False
    valid_owner = False

    # Check accounts
    acct_records = read_fixed_records(acct_path, ACCT_LEN)
    for arec in acct_records:
        aid = arec[0:4]
        if aid == buyer_id:
            buyer_found = True
        if aid == seller_id:
            seller_found = True

    # Check books
    book_records = read_fixed_records(book_path, BOOK_LEN)
    for brec in book_records:
        bid = brec[0:4]
        if bid == book_id:
            book_found = True
            owner = brec[24:28]
            if owner == seller_id:
                valid_owner = True

    print(" ")  # matches COBOL DISPLAY " "

    if buyer_found and seller_found and book_found and valid_owner:
        # Process transaction
        # Update accounts
        for i, arec in enumerate(acct_records):
            aid = arec[0:4]
            bal_str = arec[24:34]
            try:
                bal = int(bal_str)
            except ValueError:
                bal = 0
            if aid == buyer_id:
                bal -= amount
                new_bal = f"{bal:010d}"
                acct_records[i] = arec[0:24] + new_bal
            if aid == seller_id:
                bal += amount
                new_bal = f"{bal:010d}"
                acct_records[i] = arec[0:24] + new_bal
        write_fixed_records(acct_path, acct_records)

        # Update books
        for i, brec in enumerate(book_records):
            bid = brec[0:4]
            if bid == book_id:
                book_records[i] = brec[0:24] + buyer_id
        write_fixed_records(book_path, book_records)

        # Append transaction
        # amount as 10 digits, buyer, seller
        trans_rec = book_id + f"{amount:010d}" + seller_id + buyer_id
        # Ensure length 22
        if len(trans_rec) < TRANS_LEN:
            trans_rec = trans_rec.ljust(TRANS_LEN)
        trans_records = read_fixed_records(trans_path, TRANS_LEN)
        trans_records.append(trans_rec)
        write_fixed_records(trans_path, trans_records)

        print("Transaction completed successfully")
    else:
        print("Transaction failed due to validation errors")

if __name__ == "__main__":
    main()
