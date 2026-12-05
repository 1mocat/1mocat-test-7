#!/usr/bin/env python3
import os

def read_fixed_file(path, record_len):
    if not os.path.exists(path):
        return []
    with open(path, 'rb') as f:
        data = f.read()
    records = []
    for i in range(0, len(data), record_len):
        rec = data[i:i+record_len]
        if len(rec) < record_len:
            rec += b' ' * (record_len - len(rec))
        records.append(rec)
    return records

def write_fixed_file(path, records, record_len):
    with open(path, 'wb') as f:
        for rec in records:
            if len(rec) != record_len:
                rec = rec[:record_len].ljust(record_len, b' ')
            f.write(rec)

def parse_amount(amount_bytes):
    # Treat spaces as zeros, as in GnuCOBOL numeric fields
    s = amount_bytes.decode('ascii', errors='replace').replace(' ', '0')
    # Ensure only digits
    s = ''.join(c if c.isdigit() else '0' for c in s)
    return int(s) if s else 0

def format_amount(amt, width=10):
    # Unsigned 10 digits, wrap around 10**width
    amt = amt % (10 ** width)
    return f"{amt:0{width}d}".encode('ascii')

def main():
    # Record lengths
    ACCOUNT_LEN = 34  # 4+20+10
    BOOK_LEN = 28     # 4+20+4
    TRANS_LEN = 22    # 4+10+4+4
    INPUT_LEN = 22    # 4+4+4+10

    # Read input
    input_path = 'src/INPUT.DAT'
    if not os.path.exists(input_path):
        print("Error: Input file is empty")
        return
    with open(input_path, 'rb') as f:
        input_data = f.read()
    if len(input_data) == 0:
        print("Error: Input file is empty")
        return
    input_rec = input_data[:INPUT_LEN].ljust(INPUT_LEN, b' ')
    buyer_id = input_rec[0:4]
    seller_id = input_rec[4:8]
    book_id = input_rec[8:12]
    amount_bytes = input_rec[12:22]
    amount = parse_amount(amount_bytes)

    # Validate
    accounts = read_fixed_file('data/ACCOUNTS.DAT', ACCOUNT_LEN)
    books = read_fixed_file('data/BOOKS.DAT', BOOK_LEN)

    buyer_found = False
    seller_found = False
    book_found = False
    valid_owner = False

    for rec in accounts:
        acc_id = rec[0:4]
        if acc_id == buyer_id:
            buyer_found = True
        if acc_id == seller_id:
            seller_found = True

    for rec in books:
        b_id = rec[0:4]
        owner = rec[24:28]
        if b_id == book_id:
            book_found = True
            if owner == seller_id:
                valid_owner = True

    print(" ")  # DISPLAY " "

    if buyer_found and seller_found and book_found and valid_owner:
        # Process transaction
        # Update accounts
        new_accounts = []
        for rec in accounts:
            acc_id = rec[0:4]
            name = rec[4:24]
            bal_bytes = rec[24:34]
            bal = parse_amount(bal_bytes)
            if acc_id == buyer_id:
                bal = (bal - amount) % 10**10
            if acc_id == seller_id:
                bal = (bal + amount) % 10**10
            new_rec = acc_id + name + format_amount(bal)
            new_accounts.append(new_rec)
        write_fixed_file('data/ACCOUNTS.DAT', new_accounts, ACCOUNT_LEN)

        # Update books
        new_books = []
        for rec in books:
            b_id = rec[0:4]
            title = rec[4:24]
            owner = rec[24:28]
            if b_id == book_id:
                owner = buyer_id
            new_rec = b_id + title + owner
            new_books.append(new_rec)
        write_fixed_file('data/BOOKS.DAT', new_books, BOOK_LEN)

        # Append transaction
        trans_rec = book_id + format_amount(amount) + seller_id + buyer_id
        with open('data/TRANSACTIONS.DAT', 'ab') as f:
            f.write(trans_rec)

        print("Transaction completed successfully")
    else:
        print("Transaction failed due to validation errors")

if __name__ == '__main__':
    main()
