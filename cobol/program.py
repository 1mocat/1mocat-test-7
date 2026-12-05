#!/usr/bin/env python3
"""Reimplementation of src/program.cbl for GnuCOBOL 3.

Run from the cobol/ directory. Reads src/INPUT.DAT and updates
data/ACCOUNTS.DAT, data/BOOKS.DAT, and data/TRANSACTIONS.DAT with the
same fixed-length sequential layout and numeric rules as GnuCOBOL 3.
"""

import sys
from pathlib import Path

INPUT_PATH = "src/INPUT.DAT"
ACCOUNTS_PATH = "data/ACCOUNTS.DAT"
BOOKS_PATH = "data/BOOKS.DAT"
TRANSACTIONS_PATH = "data/TRANSACTIONS.DAT"

INPUT_LEN = 22
ACCOUNT_LEN = 34
BOOK_LEN = 28
TRANSACTION_LEN = 22

_MASK64 = (1 << 64) - 1


class CobolAbort(Exception):
    """A fatal file-status error. GnuCOBOL stops the run for these."""


class SeqFile:
    """Fixed-length record-sequential file, GnuCOBOL 3 style.

    Records are concatenated with no delimiters. A short read at end of
    file leaves the unread tail of the record buffer as it was. REWRITE
    is allowed only after a read that filled the whole record, and only
    once; a second REWRITE or a REWRITE after a short read is status 43.
    """

    def __init__(self, path, rec_size):
        self.path = path
        self.rec_size = rec_size
        self.data = bytearray()
        self.buf = bytearray(rec_size)
        self.pos = 0
        self.read_done = False
        self.mode = None

    def open(self, mode):
        try:
            self.data = bytearray(Path(self.path).read_bytes())
        except OSError:
            raise CobolAbort()
        self.mode = mode
        self.pos = len(self.data) if mode == "extend" else 0
        self.read_done = False

    def read(self):
        self.read_done = False
        if self.pos >= len(self.data):
            return None
        n = min(self.rec_size, len(self.data) - self.pos)
        self.buf[:n] = self.data[self.pos:self.pos + n]
        self.pos += n
        if n == self.rec_size:
            self.read_done = True
        return self.buf

    def rewrite(self):
        if self.mode != "io" or not self.read_done:
            raise CobolAbort()
        self.read_done = False
        start = self.pos - self.rec_size
        if start < 0:
            raise CobolAbort()
        end = start + self.rec_size
        if len(self.data) < end:
            self.data.extend(b"\x00" * (end - len(self.data)))
        self.data[start:end] = self.buf
        self._flush()

    def append(self, record):
        if self.mode != "extend":
            raise CobolAbort()
        self.data.extend(record)
        self.pos = len(self.data)
        self._flush()

    def _flush(self):
        Path(self.path).write_bytes(self.data)


def move_display(src, src_scale, dst_size, dst_scale):
    """Numeric DISPLAY move: decimal alignment, NUL and space become '0'."""
    dst = bytearray(b"0" * dst_size)
    lf1 = -src_scale
    lf2 = -dst_scale
    hf1 = len(src) + lf1
    hf2 = dst_size + lf2
    lcf = max(lf1, lf2)
    gcf = min(hf1, hf2)
    if gcf > lcf:
        csize = gcf - lcf
        p = hf1 - gcf
        q = hf2 - gcf
        for i in range(csize):
            b = src[p + i]
            dst[q + i] = 0x30 if b in (0x00, 0x20) else b
    return bytes(dst)


def parse_display(data, scale):
    """Decode an unsigned DISPLAY field the way libcob 3.1 does.

    Returns (unscaled_integer, scale). The numeric value is
    unscaled_integer * 10**(-scale).
    """
    if data[0] == 255:
        return 10 ** len(data), scale
    if data[0] == 0:
        return -(10 ** len(data)), scale

    size = len(data)
    i = 0
    while size > 1 and (data[i] & 0x0F) == 0:
        size -= 1
        i += 1

    n = 0
    for j in range(i, i + size):
        if n:
            n = (n * 10) & _MASK64
        n = (n + (data[j] - 48)) & _MASK64
    return n, scale


def format_unsigned(value, width):
    """Store into unsigned PIC 9: absolute value, keep the low-order digits."""
    digits = abs(value) % (10 ** width)
    return f"{digits:0{width}d}".encode("ascii")


def apply_amount(balance, ws_amount, op):
    """ADD/SUBTRACT WS-AMOUNT (9(10)V99) to/from a PIC 9(10) balance."""
    bal, bal_scale = parse_display(balance, 0)
    amt, amt_scale = parse_display(ws_amount, 2)
    if bal_scale < amt_scale:
        bal *= 10 ** (amt_scale - bal_scale)
        bal_scale = amt_scale
    elif amt_scale < bal_scale:
        amt *= 10 ** (bal_scale - amt_scale)
        amt_scale = bal_scale
    result = (bal - amt) if op == "sub" else (bal + amt)
    if bal_scale > 0:
        div = 10 ** bal_scale
        if result < 0:
            result = -((-result) // div)
        else:
            result //= div
    elif bal_scale < 0:
        result *= 10 ** (-bal_scale)
    return format_unsigned(result, 10)


def run():
    accounts = SeqFile(ACCOUNTS_PATH, ACCOUNT_LEN)
    books = SeqFile(BOOKS_PATH, BOOK_LEN)

    inp = SeqFile(INPUT_PATH, INPUT_LEN)
    inp.open("input")
    rec = inp.read()
    if rec is None:
        print("Error: Input file is empty")
        return

    buyer = bytes(rec[0:4])
    seller = bytes(rec[4:8])
    book = bytes(rec[8:12])
    ws_amount = move_display(bytes(rec[12:22]), 0, 12, 2)

    buyer_found = False
    seller_found = False
    book_found = False
    valid_owner = False

    accounts.open("input")
    while True:
        rec = accounts.read()
        if rec is None:
            break
        acct_id = bytes(rec[0:4])
        if acct_id == buyer:
            buyer_found = True
        if acct_id == seller:
            seller_found = True

    books.open("input")
    while True:
        rec = books.read()
        if rec is None:
            break
        if bytes(rec[0:4]) == book:
            book_found = True
            if bytes(rec[24:28]) == seller:
                valid_owner = True

    print(" ")
    if not (buyer_found and seller_found and book_found and valid_owner):
        print("Transaction failed due to validation errors")
        return

    accounts.open("io")
    while True:
        rec = accounts.read()
        if rec is None:
            break
        acct_id = bytes(rec[0:4])
        if acct_id == buyer:
            accounts.buf[24:34] = apply_amount(bytes(rec[24:34]), ws_amount, "sub")
            accounts.rewrite()
        if acct_id == seller:
            accounts.buf[24:34] = apply_amount(bytes(rec[24:34]), ws_amount, "add")
            accounts.rewrite()

    books.open("io")
    while True:
        rec = books.read()
        if rec is None:
            break
        if bytes(rec[0:4]) == book:
            books.buf[24:28] = buyer
            books.rewrite()

    trans_amount = move_display(ws_amount, 2, 10, 0)
    transactions = SeqFile(TRANSACTIONS_PATH, TRANSACTION_LEN)
    transactions.open("extend")
    transactions.append(book + trans_amount + seller + buyer)
    print("Transaction completed successfully")


def main():
    try:
        run()
    except CobolAbort:
        sys.exit(1)


if __name__ == "__main__":
    main()
