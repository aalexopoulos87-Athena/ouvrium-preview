#!/usr/bin/env python3
"""Unit tests for tools/ban_scan.py, including the 'ticket' ban and card-name exception."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ban_scan

def test_ticket_caught_in_copy():
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "index.html")
        open(p, "w", encoding="utf-8").write("<p>Open a pack ticket today</p>")
        hits = ban_scan.scan_repo(td)
        assert len(hits["ticket"]) == 1, f"Expected 1 ticket hit, got {hits['ticket']}"

def test_ticket_card_name_exception_in_shop_data():
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "assets"))
        p = os.path.join(td, "assets", "shop-data.js")
        open(p, "w", encoding="utf-8").write('var X = [{"t":"Madolche Ticket - ABYR-EN061 - Common - Unlimited"}];')
        hits = ban_scan.scan_repo(td)
        assert len(hits["ticket"]) == 0, f"Expected card-name exception to allow Madolche Ticket, got {hits['ticket']}"

def test_non_card_ticket_in_shop_data_still_caught():
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "assets"))
        p = os.path.join(td, "assets", "shop-data.js")
        open(p, "w", encoding="utf-8").write('var X = "Buy a pack ticket here";')
        hits = ban_scan.scan_repo(td)
        assert len(hits["ticket"]) == 1, f"Expected non-card ticket to be caught, got {hits['ticket']}"

if __name__ == "__main__":
    test_ticket_caught_in_copy()
    test_ticket_card_name_exception_in_shop_data()
    test_non_card_ticket_in_shop_data_still_caught()
    print("test_ban_scan: all 3 tests passed")
