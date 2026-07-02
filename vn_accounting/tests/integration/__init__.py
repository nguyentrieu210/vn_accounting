# -*- coding: utf-8 -*-
# Copyright (c) 2026, Trieu Nguyen
# License: MIT
"""Integration test package cho vn_accounting.

CHẠY ĐƯỢC (đầy đủ) chỉ trên server có bench + site:
    bench --site <site> run-tests --app vn_accounting --module \\
        vn_accounting.tests.integration.test_provision

CHẠY TRÊN MÁY TRẦN (không frappe / không site) — mọi module trong package này
PHẢI import được và SKIP SẠCH, không lỗi collection:
    cd C:/Toka/vn_accounting
    python -m unittest discover -s vn_accounting/tests -t .

Cơ chế skip-guard chung nằm ở base.py: mọi module test import
`from vn_accounting.tests.integration.base import (...)` (base tự bọc guard
import frappe) và gọi requires_site() trong setUpModule(). Nhờ đó:
- Không cài frappe   -> base import an toàn (frappe=None), setUpModule SkipTest.
- Có frappe, không site -> setUpModule SkipTest (không có site context).
- Có bench + site      -> chạy thật.
"""
