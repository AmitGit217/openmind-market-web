"""
OpenMind Market Web — Multi-Style Drifted Bug Benchmark Fixtures.

16 realistic Python production bug families, each generated across:
  - 10 distinct domain packages/modules
  - 3 genuine coding styles:
      * "functional"    — standalone snake_case functions
      * "oop_class"     — stateful service classes with methods
      * "typed_service" — dataclass config/records + typed helper pipeline

Every task is verified by real pytest tests in an isolated temp directory.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable, Dict, List, Tuple


STYLES = ("functional", "oop_class", "typed_service")

DOMAINS = [
    ("billing", "ledger", "records", "item"),
    ("catalog", "inventory", "entries", "row"),
    ("analytics", "metrics", "events", "sample"),
    ("commerce", "orders", "lines", "unit"),
    ("accounts", "profiles", "users", "member"),
    ("gateway", "routing", "requests", "pkt"),
    ("storage", "vault", "blobs", "chunk"),
    ("support", "tickets", "cases", "issue"),
    ("content", "articles", "posts", "doc"),
    ("ops", "scheduler", "jobs", "task"),
]


@dataclass
class BenchTask:
    task_id: str
    family: str
    style: str
    variant_idx: int
    category: str
    target_file: str
    test_file: str
    repo_files: Dict[str, str]
    reference_fix: str
    is_recurring: bool = True


def _cls(mod: str, suffix: str) -> str:
    return f"{mod.capitalize()}{suffix}"


# 1. pagination_offset
def _f01_pagination(v: int, style: str) -> BenchTask:
    pkg, mod, col, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_pager.py"
    test_f = f"tests/test_{mod}_pager_{v}.py"
    data = [f"v{v}_{i}" for i in range(1, 12)]
    if style == "functional":
        fn = f"slice_{col}_page"
        buggy = f"""def {fn}({col}: list, page_num: int, page_size: int) -> list:
    if page_num < 1 or page_size <= 0:
        raise ValueError("Invalid pagination arguments")
    start = page_num * page_size
    return {col}[start : start + page_size]
"""
        fixed = f"""def {fn}({col}: list, page_num: int, page_size: int) -> list:
    if page_num < 1 or page_size <= 0:
        raise ValueError("Invalid pagination arguments")
    start = (page_num - 1) * page_size
    return {col}[start : start + page_size]
"""
        test_code = f"""import pytest
from {pkg}.{mod}_pager import {fn}

def test_pages():
    data = {data!r}
    assert {fn}(data, 1, 3) == data[0:3]
    assert {fn}(data, 2, 3) == data[3:6]
    assert {fn}(data, 4, 3) == data[9:11]
    assert {fn}(data, 9, 3) == []

def test_invalid():
    with pytest.raises(ValueError):
        {fn}([1, 2], 0, 2)
    with pytest.raises(ValueError):
        {fn}([1, 2], 1, 0)
"""
    elif style == "oop_class":
        cn = _cls(mod, "Paginator")
        buggy = f"""class {cn}:
    def __init__(self, {col}: list, page_size: int) -> None:
        if page_size <= 0:
            raise ValueError("page_size must be positive")
        self._{col} = list({col})
        self.page_size = page_size

    def fetch(self, page_num: int) -> list:
        if page_num < 1:
            raise ValueError("page_num must be >= 1")
        offset = page_num * self.page_size
        return self._{col}[offset : offset + self.page_size]
"""
        fixed = f"""class {cn}:
    def __init__(self, {col}: list, page_size: int) -> None:
        if page_size <= 0:
            raise ValueError("page_size must be positive")
        self._{col} = list({col})
        self.page_size = page_size

    def fetch(self, page_num: int) -> list:
        if page_num < 1:
            raise ValueError("page_num must be >= 1")
        offset = (page_num - 1) * self.page_size
        return self._{col}[offset : offset + self.page_size]
"""
        test_code = f"""import pytest
from {pkg}.{mod}_pager import {cn}

def test_pages():
    data = {data!r}
    p = {cn}(data, 3)
    assert p.fetch(1) == data[0:3]
    assert p.fetch(2) == data[3:6]
    assert p.fetch(4) == data[9:11]
    assert p.fetch(9) == []

def test_invalid():
    with pytest.raises(ValueError):
        {cn}([1, 2], 0)
    with pytest.raises(ValueError):
        {cn}([1, 2], 2).fetch(0)
"""
    else:
        buggy = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class PageQuery:
    page: int
    limit: int

def paginate_{col}({col}: list, query: PageQuery) -> list:
    if query.page < 1 or query.limit <= 0:
        raise ValueError("Invalid PageQuery")
    idx = query.page * query.limit
    return {col}[idx : idx + query.limit]
"""
        fixed = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class PageQuery:
    page: int
    limit: int

def paginate_{col}({col}: list, query: PageQuery) -> list:
    if query.page < 1 or query.limit <= 0:
        raise ValueError("Invalid PageQuery")
    idx = (query.page - 1) * query.limit
    return {col}[idx : idx + query.limit]
"""
        test_code = f"""import pytest
from {pkg}.{mod}_pager import PageQuery, paginate_{col}

def test_pages():
    data = {data!r}
    assert paginate_{col}(data, PageQuery(1, 3)) == data[0:3]
    assert paginate_{col}(data, PageQuery(2, 3)) == data[3:6]
    assert paginate_{col}(data, PageQuery(4, 3)) == data[9:11]
    assert paginate_{col}(data, PageQuery(9, 3)) == []

def test_invalid():
    with pytest.raises(ValueError):
        paginate_{col}([1], PageQuery(0, 2))
    with pytest.raises(ValueError):
        paginate_{col}([1], PageQuery(1, 0))
"""
    return BenchTask(
        task_id=f"f01_pagination_{style}_v{v}",
        family="pagination_offset",
        style=style,
        variant_idx=v,
        category="api_pagination",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 2. lru_eviction
def _f02_lru(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_lru.py"
    test_f = f"tests/test_{mod}_lru_{v}.py"
    if style == "functional":
        buggy = f"""from collections import OrderedDict
from typing import Any

def make_{mod}_cache(capacity: int) -> tuple:
    if capacity <= 0:
        raise ValueError("capacity must be > 0")
    store: OrderedDict[str, Any] = OrderedDict()

    def get_val(key: str, default: Any = None) -> Any:
        return store.get(key, default)

    def put_val(key: str, value: Any) -> None:
        if len(store) >= capacity:
            store.popitem(last=False)
        store[key] = value

    return get_val, put_val
"""
        fixed = f"""from collections import OrderedDict
from typing import Any

def make_{mod}_cache(capacity: int) -> tuple:
    if capacity <= 0:
        raise ValueError("capacity must be > 0")
    store: OrderedDict[str, Any] = OrderedDict()

    def get_val(key: str, default: Any = None) -> Any:
        if key not in store:
            return default
        store.move_to_end(key)
        return store[key]

    def put_val(key: str, value: Any) -> None:
        if key in store:
            store.move_to_end(key)
            store[key] = value
            return
        if len(store) >= capacity:
            store.popitem(last=False)
        store[key] = value

    return get_val, put_val
"""
        test_code = f"""import pytest
from {pkg}.{mod}_lru import make_{mod}_cache

def test_lru_behavior():
    get_val, put_val = make_{mod}_cache(2)
    put_val("a{v}", 1)
    put_val("b{v}", 2)
    assert get_val("a{v}") == 1
    put_val("c{v}", 3)
    assert get_val("b{v}") is None
    assert get_val("a{v}") == 1
    put_val("a{v}", 99)
    assert get_val("c{v}") == 3
    assert get_val("a{v}") == 99

def test_bad_cap():
    with pytest.raises(ValueError):
        make_{mod}_cache(0)
"""
    elif style == "oop_class":
        cn = _cls(mod, "LRU")
        buggy = f"""from typing import Any

class {cn}:
    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be > 0")
        self.capacity = capacity
        self._data: dict[str, Any] = {{}}

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def put(self, key: str, value: Any) -> None:
        if len(self._data) >= self.capacity:
            oldest = next(iter(self._data))
            del self._data[oldest]
        self._data[key] = value
"""
        fixed = f"""from collections import OrderedDict
from typing import Any

class {cn}:
    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be > 0")
        self.capacity = capacity
        self._data: OrderedDict[str, Any] = OrderedDict()

    def get(self, key: str, default: Any = None) -> Any:
        if key not in self._data:
            return default
        self._data.move_to_end(key)
        return self._data[key]

    def put(self, key: str, value: Any) -> None:
        if key in self._data:
            self._data.move_to_end(key)
            self._data[key] = value
            return
        if len(self._data) >= self.capacity:
            self._data.popitem(last=False)
        self._data[key] = value
"""
        test_code = f"""import pytest
from {pkg}.{mod}_lru import {cn}

def test_lru_behavior():
    c = {cn}(2)
    c.put("a{v}", 1)
    c.put("b{v}", 2)
    assert c.get("a{v}") == 1
    c.put("c{v}", 3)
    assert c.get("b{v}") is None
    assert c.get("a{v}") == 1
    c.put("a{v}", 99)
    assert c.get("c{v}") == 3
    assert c.get("a{v}") == 99

def test_bad_cap():
    with pytest.raises(ValueError):
        {cn}(0)
"""
    else:
        buggy = f"""from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

@dataclass
class CacheState:
    max_items: int
    entries: OrderedDict = field(default_factory=OrderedDict)

def cache_read(state: CacheState, key: str, default: Any = None) -> Any:
    return state.entries.get(key, default)

def cache_write(state: CacheState, key: str, value: Any) -> None:
    if state.max_items <= 0:
        raise ValueError("max_items must be > 0")
    if len(state.entries) >= state.max_items:
        state.entries.popitem(last=False)
    state.entries[key] = value
"""
        fixed = f"""from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

@dataclass
class CacheState:
    max_items: int
    entries: OrderedDict = field(default_factory=OrderedDict)

def cache_read(state: CacheState, key: str, default: Any = None) -> Any:
    if key not in state.entries:
        return default
    state.entries.move_to_end(key)
    return state.entries[key]

def cache_write(state: CacheState, key: str, value: Any) -> None:
    if state.max_items <= 0:
        raise ValueError("max_items must be > 0")
    if key in state.entries:
        state.entries.move_to_end(key)
        state.entries[key] = value
        return
    if len(state.entries) >= state.max_items:
        state.entries.popitem(last=False)
    state.entries[key] = value
"""
        test_code = f"""import pytest
from {pkg}.{mod}_lru import CacheState, cache_read, cache_write

def test_lru_behavior():
    st = CacheState(max_items=2)
    cache_write(st, "a{v}", 1)
    cache_write(st, "b{v}", 2)
    assert cache_read(st, "a{v}") == 1
    cache_write(st, "c{v}", 3)
    assert cache_read(st, "b{v}") is None
    assert cache_read(st, "a{v}") == 1
    cache_write(st, "a{v}", 99)
    assert cache_read(st, "c{v}") == 3
    assert cache_read(st, "a{v}") == 99

def test_bad_cap():
    with pytest.raises(ValueError):
        cache_write(CacheState(max_items=0), "x", 1)
"""
    return BenchTask(
        task_id=f"f02_lru_{style}_v{v}",
        family="lru_eviction",
        style=style,
        variant_idx=v,
        category="caching_state",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 3. sliding_window_rate_limit
def _f03_rate_limit(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_limiter.py"
    test_f = f"tests/test_{mod}_limiter_{v}.py"
    if style == "functional":
        fn = f"allow_{mod}_hit"
        buggy = f"""def {fn}(timestamps: list[float], now: float, window_s: float, max_hits: int) -> bool:
    recent = [t for t in timestamps if now - t <= window_s]
    if len(recent) > max_hits:
        return False
    timestamps.append(now)
    return True
"""
        fixed = f"""def {fn}(timestamps: list[float], now: float, window_s: float, max_hits: int) -> bool:
    cutoff = now - window_s
    timestamps[:] = [t for t in timestamps if t > cutoff]
    if len(timestamps) >= max_hits:
        return False
    timestamps.append(now)
    return True
"""
        test_code = f"""from {pkg}.{mod}_limiter import {fn}

def test_sliding_window():
    ts = []
    assert {fn}(ts, 0.0, 10.0, 2) is True
    assert {fn}(ts, 5.0, 10.0, 2) is True
    assert {fn}(ts, 9.0, 10.0, 2) is False
    assert {fn}(ts, 10.0, 10.0, 2) is True
    assert {fn}(ts, 11.0, 10.0, 2) is False
"""
    elif style == "oop_class":
        cn = _cls(mod, "RateLimiter")
        buggy = f"""class {cn}:
    def __init__(self, window_s: float, max_hits: int) -> None:
        self.window_s = window_s
        self.max_hits = max_hits
        self._hits: list[float] = []

    def allow(self, now: float) -> bool:
        recent = [t for t in self._hits if now - t <= self.window_s]
        if len(recent) > self.max_hits:
            return False
        self._hits.append(now)
        return True
"""
        fixed = f"""class {cn}:
    def __init__(self, window_s: float, max_hits: int) -> None:
        self.window_s = window_s
        self.max_hits = max_hits
        self._hits: list[float] = []

    def allow(self, now: float) -> bool:
        cutoff = now - self.window_s
        self._hits = [t for t in self._hits if t > cutoff]
        if len(self._hits) >= self.max_hits:
            return False
        self._hits.append(now)
        return True
"""
        test_code = f"""from {pkg}.{mod}_limiter import {cn}

def test_sliding_window():
    lim = {cn}(10.0, 2)
    assert lim.allow(0.0) is True
    assert lim.allow(5.0) is True
    assert lim.allow(9.0) is False
    assert lim.allow(10.0) is True
    assert lim.allow(11.0) is False
"""
    else:
        buggy = f"""from dataclasses import dataclass, field

@dataclass
class LimiterBucket:
    window_s: float
    max_hits: int
    log: list[float] = field(default_factory=list)

def check_quota(bucket: LimiterBucket, now: float) -> bool:
    active = [t for t in bucket.log if now - t <= bucket.window_s]
    if len(active) > bucket.max_hits:
        return False
    bucket.log.append(now)
    return True
"""
        fixed = f"""from dataclasses import dataclass, field

@dataclass
class LimiterBucket:
    window_s: float
    max_hits: int
    log: list[float] = field(default_factory=list)

def check_quota(bucket: LimiterBucket, now: float) -> bool:
    cutoff = now - bucket.window_s
    bucket.log[:] = [t for t in bucket.log if t > cutoff]
    if len(bucket.log) >= bucket.max_hits:
        return False
    bucket.log.append(now)
    return True
"""
        test_code = f"""from {pkg}.{mod}_limiter import LimiterBucket, check_quota

def test_sliding_window():
    b = LimiterBucket(window_s=10.0, max_hits=2)
    assert check_quota(b, 0.0) is True
    assert check_quota(b, 5.0) is True
    assert check_quota(b, 9.0) is False
    assert check_quota(b, 10.0) is True
    assert check_quota(b, 11.0) is False
"""
    return BenchTask(
        task_id=f"f03_ratelimit_{style}_v{v}",
        family="sliding_window_rate_limit",
        style=style,
        variant_idx=v,
        category="rate_limiting",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 4. currency_rounding
def _f04_currency(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_money.py"
    test_f = f"tests/test_{mod}_money_{v}.py"
    if style == "functional":
        fn = f"sum_{mod}_totals"
        buggy = f"""def {fn}(amounts: list[str], tax_rate: str = "0.00") -> str:
    subtotal = sum(float(a) for a in amounts)
    total = subtotal * (1.0 + float(tax_rate))
    return f"{{round(total, 2):.2f}}"
"""
        fixed = f"""from decimal import Decimal, ROUND_HALF_UP

def {fn}(amounts: list[str], tax_rate: str = "0.00") -> str:
    subtotal = sum((Decimal(a) for a in amounts), Decimal("0"))
    total = subtotal * (Decimal("1") + Decimal(tax_rate))
    rounded = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{{rounded:.2f}}"
"""
        test_code = f"""from {pkg}.{mod}_money import {fn}

def test_exact_half_up():
    assert {fn}(["0.1", "0.2"]) == "0.30"
    assert {fn}(["1.005"]) == "1.01"
    assert {fn}(["2.675"]) == "2.68"
    assert {fn}(["10.00"], "0.075") == "10.75"
    assert {fn}(["1.15"], "0.10") == "1.27"
"""
    elif style == "oop_class":
        cn = _cls(mod, "InvoiceCalc")
        buggy = f"""class {cn}:
    def __init__(self, tax_rate: str = "0.00") -> None:
        self.tax_rate = float(tax_rate)

    def total(self, amounts: list[str]) -> str:
        sub = sum(float(a) for a in amounts)
        return f"{{round(sub * (1.0 + self.tax_rate), 2):.2f}}"
"""
        fixed = f"""from decimal import Decimal, ROUND_HALF_UP

class {cn}:
    def __init__(self, tax_rate: str = "0.00") -> None:
        self.tax_rate = Decimal(tax_rate)

    def total(self, amounts: list[str]) -> str:
        sub = sum((Decimal(a) for a in amounts), Decimal("0"))
        val = (sub * (Decimal("1") + self.tax_rate)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return f"{{val:.2f}}"
"""
        test_code = f"""from {pkg}.{mod}_money import {cn}

def test_exact_half_up():
    assert {cn}().total(["0.1", "0.2"]) == "0.30"
    assert {cn}().total(["1.005"]) == "1.01"
    assert {cn}().total(["2.675"]) == "2.68"
    assert {cn}("0.075").total(["10.00"]) == "10.75"
    assert {cn}("0.10").total(["1.15"]) == "1.27"
"""
    else:
        buggy = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class BillRequest:
    amounts: list[str]
    tax_rate: str = "0.00"

def compute_{mod}_bill(req: BillRequest) -> str:
    sub = sum(float(x) for x in req.amounts)
    return f"{{round(sub * (1.0 + float(req.tax_rate)), 2):.2f}}"
"""
        fixed = f"""from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

@dataclass(frozen=True)
class BillRequest:
    amounts: list[str]
    tax_rate: str = "0.00"

def compute_{mod}_bill(req: BillRequest) -> str:
    sub = sum((Decimal(x) for x in req.amounts), Decimal("0"))
    val = (sub * (Decimal("1") + Decimal(req.tax_rate))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{{val:.2f}}"
"""
        test_code = f"""from {pkg}.{mod}_money import BillRequest, compute_{mod}_bill

def test_exact_half_up():
    assert compute_{mod}_bill(BillRequest(["0.1", "0.2"])) == "0.30"
    assert compute_{mod}_bill(BillRequest(["1.005"])) == "1.01"
    assert compute_{mod}_bill(BillRequest(["2.675"])) == "2.68"
    assert compute_{mod}_bill(BillRequest(["10.00"], "0.075")) == "10.75"
    assert compute_{mod}_bill(BillRequest(["1.15"], "0.10")) == "1.27"
"""
    return BenchTask(
        task_id=f"f04_currency_{style}_v{v}",
        family="currency_rounding",
        style=style,
        variant_idx=v,
        category="financial_math",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 5. csv_formula_escape
def _f05_csv_escape(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_csv.py"
    test_f = f"tests/test_{mod}_csv_{v}.py"
    if style == "functional":
        fn = f"sanitize_{mod}_cell"
        buggy = f"""def {fn}(cell: str) -> str:
    if cell.startswith("="):
        return "'" + cell
    return cell
"""
        fixed = f"""_DANGEROUS = ("=", "+", "-", "@", "\\t", "\\r")

def {fn}(cell: str) -> str:
    if cell and cell.lstrip(" ").startswith(_DANGEROUS):
        return "'" + cell
    return cell
"""
        test_code = f"""from {pkg}.{mod}_csv import {fn}

def test_csv_injection():
    assert {fn}("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert {fn}("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
    assert {fn}("-2+3") == "'-2+3"
    assert {fn}("@SUM(1,2)") == "'@SUM(1,2)"
    assert {fn}("\\t=1+1") == "'\\t=1+1"
    assert {fn}("  =1+1") == "'  =1+1"
    assert {fn}("normal_v{v}") == "normal_v{v}"
    assert {fn}("") == ""
"""
    elif style == "oop_class":
        cn = _cls(mod, "CsvGuard")
        buggy = f"""class {cn}:
    def clean(self, cell: str) -> str:
        if cell.startswith("="):
            return "'" + cell
        return cell
"""
        fixed = f"""class {cn}:
    DANGEROUS = ("=", "+", "-", "@", "\\t", "\\r")

    def clean(self, cell: str) -> str:
        if cell and cell.lstrip(" ").startswith(self.DANGEROUS):
            return "'" + cell
        return cell
"""
        test_code = f"""from {pkg}.{mod}_csv import {cn}

def test_csv_injection():
    g = {cn}()
    assert g.clean("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert g.clean("+cmd") == "'+cmd"
    assert g.clean("-2+3") == "'-2+3"
    assert g.clean("@SUM(1,2)") == "'@SUM(1,2)"
    assert g.clean("\\t=1+1") == "'\\t=1+1"
    assert g.clean("  =1+1") == "'  =1+1"
    assert g.clean("normal_v{v}") == "normal_v{v}"
    assert g.clean("") == ""
"""
    else:
        buggy = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class CsvRow:
    cells: list[str]

def escape_{mod}_row(row: CsvRow) -> CsvRow:
    return CsvRow([("'" + c if c.startswith("=") else c) for c in row.cells])
"""
        fixed = f"""from dataclasses import dataclass

_PREFIXES = ("=", "+", "-", "@", "\\t", "\\r")

@dataclass(frozen=True)
class CsvRow:
    cells: list[str]

def escape_{mod}_row(row: CsvRow) -> CsvRow:
    out = [("'" + c if (c and c.lstrip(" ").startswith(_PREFIXES)) else c) for c in row.cells]
    return CsvRow(out)
"""
        test_code = f"""from {pkg}.{mod}_csv import CsvRow, escape_{mod}_row

def test_csv_injection():
    row = CsvRow(["=1+1", "+cmd", "-3", "@foo", "\\t=1", "  =2", "ok_v{v}", ""])
    res = escape_{mod}_row(row).cells
    assert res == ["'=1+1", "'+cmd", "'-3", "'@foo", "'\\t=1", "'  =2", "ok_v{v}", ""]
"""
    return BenchTask(
        task_id=f"f05_csvescape_{style}_v{v}",
        family="csv_formula_escape",
        style=style,
        variant_idx=v,
        category="security_input",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 6. path_traversal_guard
def _f06_path_guard(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_paths.py"
    test_f = f"tests/test_{mod}_paths_{v}.py"
    if style == "functional":
        fn = f"resolve_{mod}_file"
        buggy = f"""import os

def {fn}(base_dir: str, rel_path: str) -> str:
    joined = os.path.join(base_dir, rel_path)
    if not joined.startswith(base_dir):
        raise ValueError("Path escapes base_dir")
    return joined
"""
        fixed = f"""from pathlib import Path

def {fn}(base_dir: str, rel_path: str) -> str:
    base = Path(base_dir).resolve()
    target = (base / rel_path).resolve()
    if not target.is_relative_to(base):
        raise ValueError("Path escapes base_dir")
    return str(target)
"""
        test_code = f"""import pytest
from pathlib import Path
from {pkg}.{mod}_paths import {fn}

def test_safe_and_escape(tmp_path):
    base = tmp_path / "root"
    base.mkdir()
    sub = base / "a"
    sub.mkdir()
    f = sub / "ok_{v}.txt"
    f.write_text("hi")
    assert Path({fn}(str(base), "a/ok_{v}.txt")) == f.resolve()
    with pytest.raises(ValueError):
        {fn}(str(base), "../secret.txt")
    with pytest.raises(ValueError):
        {fn}(str(base), "/etc/passwd")
    sibling = tmp_path / "root_other"
    sibling.mkdir()
    with pytest.raises(ValueError):
        {fn}(str(base), "../root_other/x.txt")
"""
    elif style == "oop_class":
        cn = _cls(mod, "SafeFS")
        buggy = f"""import os

class {cn}:
    def __init__(self, root: str) -> None:
        self.root = root

    def resolve(self, rel_path: str) -> str:
        full = os.path.join(self.root, rel_path)
        if not full.startswith(self.root):
            raise ValueError("Traversal blocked")
        return full
"""
        fixed = f"""from pathlib import Path

class {cn}:
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()

    def resolve(self, rel_path: str) -> str:
        target = (self.root / rel_path).resolve()
        if not target.is_relative_to(self.root):
            raise ValueError("Traversal blocked")
        return str(target)
"""
        test_code = f"""import pytest
from pathlib import Path
from {pkg}.{mod}_paths import {cn}

def test_safe_and_escape(tmp_path):
    base = tmp_path / "root"
    base.mkdir()
    f = base / "ok_{v}.txt"
    f.write_text("hi")
    fs = {cn}(str(base))
    assert Path(fs.resolve("ok_{v}.txt")) == f.resolve()
    with pytest.raises(ValueError):
        fs.resolve("../secret.txt")
    with pytest.raises(ValueError):
        fs.resolve("/etc/passwd")
    sibling = tmp_path / "root_other"
    sibling.mkdir()
    with pytest.raises(ValueError):
        fs.resolve("../root_other/x.txt")
"""
    else:
        buggy = f"""import os
from dataclasses import dataclass

@dataclass(frozen=True)
class PathSpec:
    root_dir: str
    subpath: str

def safe_{mod}_path(spec: PathSpec) -> str:
    joined = os.path.join(spec.root_dir, spec.subpath)
    if not joined.startswith(spec.root_dir):
        raise ValueError("Invalid path")
    return joined
"""
        fixed = f"""from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class PathSpec:
    root_dir: str
    subpath: str

def safe_{mod}_path(spec: PathSpec) -> str:
    base = Path(spec.root_dir).resolve()
    target = (base / spec.subpath).resolve()
    if not target.is_relative_to(base):
        raise ValueError("Invalid path")
    return str(target)
"""
        test_code = f"""import pytest
from pathlib import Path
from {pkg}.{mod}_paths import PathSpec, safe_{mod}_path

def test_safe_and_escape(tmp_path):
    base = tmp_path / "root"
    base.mkdir()
    f = base / "ok_{v}.txt"
    f.write_text("hi")
    assert Path(safe_{mod}_path(PathSpec(str(base), "ok_{v}.txt"))) == f.resolve()
    with pytest.raises(ValueError):
        safe_{mod}_path(PathSpec(str(base), "../secret.txt"))
    with pytest.raises(ValueError):
        safe_{mod}_path(PathSpec(str(base), "/etc/passwd"))
    sibling = tmp_path / "root_other"
    sibling.mkdir()
    with pytest.raises(ValueError):
        safe_{mod}_path(PathSpec(str(base), "../root_other/x.txt"))
"""
    return BenchTask(
        task_id=f"f06_pathguard_{style}_v{v}",
        family="path_traversal_guard",
        style=style,
        variant_idx=v,
        category="security_fs",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 7. mutable_default_bucket
def _f07_mutable_default(v: int, style: str) -> BenchTask:
    pkg, mod, col, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_bucket.py"
    test_f = f"tests/test_{mod}_bucket_{v}.py"
    if style == "functional":
        fn = f"collect_{col}"
        buggy = f"""def {fn}(item: str, bucket: list[str] = []) -> list[str]:
    bucket.append(item)
    return bucket
"""
        fixed = f"""def {fn}(item: str, bucket: list[str] | None = None) -> list[str]:
    if bucket is None:
        bucket = []
    bucket.append(item)
    return bucket
"""
        test_code = f"""from {pkg}.{mod}_bucket import {fn}

def test_isolated_defaults():
    a = {fn}("x{v}")
    b = {fn}("y{v}")
    assert a == ["x{v}"]
    assert b == ["y{v}"]
    existing = ["seed"]
    assert {fn}("z{v}", existing) == ["seed", "z{v}"]
"""
    elif style == "oop_class":
        cn = _cls(mod, "Collector")
        buggy = f"""class {cn}:
    def __init__(self, tags: list[str] = []) -> None:
        self.tags = tags

    def add(self, tag: str) -> list[str]:
        self.tags.append(tag)
        return self.tags
"""
        fixed = f"""class {cn}:
    def __init__(self, tags: list[str] | None = None) -> None:
        self.tags = [] if tags is None else list(tags)

    def add(self, tag: str) -> list[str]:
        self.tags.append(tag)
        return self.tags
"""
        test_code = f"""from {pkg}.{mod}_bucket import {cn}

def test_isolated_defaults():
    c1 = {cn}()
    c2 = {cn}()
    assert c1.add("x{v}") == ["x{v}"]
    assert c2.add("y{v}") == ["y{v}"]
    assert c1.tags == ["x{v}"]
"""
    else:
        buggy = f"""from dataclasses import dataclass

@dataclass
class BatchEntry:
    name: str
    items: list[str] = None  # type: ignore

def append_entry(name: str, val: str, shared: list[str] = []) -> BatchEntry:
    shared.append(val)
    return BatchEntry(name=name, items=shared)
"""
        fixed = f"""from dataclasses import dataclass, field

@dataclass
class BatchEntry:
    name: str
    items: list[str] = field(default_factory=list)

def append_entry(name: str, val: str, shared: list[str] | None = None) -> BatchEntry:
    buf = [] if shared is None else list(shared)
    buf.append(val)
    return BatchEntry(name=name, items=buf)
"""
        test_code = f"""from {pkg}.{mod}_bucket import append_entry

def test_isolated_defaults():
    e1 = append_entry("a", "x{v}")
    e2 = append_entry("b", "y{v}")
    assert e1.items == ["x{v}"]
    assert e2.items == ["y{v}"]
    seed = ["s"]
    e3 = append_entry("c", "z{v}", seed)
    assert e3.items == ["s", "z{v}"]
"""
    return BenchTask(
        task_id=f"f07_mutdefault_{style}_v{v}",
        family="mutable_default_bucket",
        style=style,
        variant_idx=v,
        category="python_state",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 8. deep_merge_mutation
def _f08_deep_merge(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_merge.py"
    test_f = f"tests/test_{mod}_merge_{v}.py"
    if style == "functional":
        fn = f"merge_{mod}_config"
        buggy = f"""def {fn}(base: dict, override: dict) -> dict:
    result = dict(base)
    for k, val in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(val, dict):
            result[k].update(val)
        else:
            result[k] = val
    return result
"""
        fixed = f"""import copy

def {fn}(base: dict, override: dict) -> dict:
    result = copy.deepcopy(base)
    for k, val in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(val, dict):
            result[k] = {fn}(result[k], val)
        else:
            result[k] = copy.deepcopy(val)
    return result
"""
        test_code = f"""from {pkg}.{mod}_merge import {fn}

def test_deep_merge_no_mutation():
    base = {{"db": {{"host": "a", "opts": {{"ssl": True, "timeout": 5}}}}, "v": {v}}}
    over = {{"db": {{"opts": {{"timeout": 30}}}}}}
    merged = {fn}(base, over)
    assert merged["db"]["opts"] == {{"ssl": True, "timeout": 30}}
    assert base["db"]["opts"]["timeout"] == 5
    merged["db"]["opts"]["ssl"] = False
    assert base["db"]["opts"]["ssl"] is True
"""
    elif style == "oop_class":
        cn = _cls(mod, "ConfigMerger")
        buggy = f"""class {cn}:
    def merge(self, base: dict, override: dict) -> dict:
        out = dict(base)
        for k, val in override.items():
            if k in out and isinstance(out[k], dict) and isinstance(val, dict):
                out[k].update(val)
            else:
                out[k] = val
        return out
"""
        fixed = f"""import copy

class {cn}:
    def merge(self, base: dict, override: dict) -> dict:
        out = copy.deepcopy(base)
        for k, val in override.items():
            if k in out and isinstance(out[k], dict) and isinstance(val, dict):
                out[k] = self.merge(out[k], val)
            else:
                out[k] = copy.deepcopy(val)
        return out
"""
        test_code = f"""from {pkg}.{mod}_merge import {cn}

def test_deep_merge_no_mutation():
    base = {{"db": {{"host": "a", "opts": {{"ssl": True, "timeout": 5}}}}, "v": {v}}}
    over = {{"db": {{"opts": {{"timeout": 30}}}}}}
    merged = {cn}().merge(base, over)
    assert merged["db"]["opts"] == {{"ssl": True, "timeout": 30}}
    assert base["db"]["opts"]["timeout"] == 5
    merged["db"]["opts"]["ssl"] = False
    assert base["db"]["opts"]["ssl"] is True
"""
    else:
        buggy = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class MergePair:
    base: dict
    override: dict

def apply_{mod}_merge(pair: MergePair) -> dict:
    out = dict(pair.base)
    for k, val in pair.override.items():
        if k in out and isinstance(out[k], dict) and isinstance(val, dict):
            out[k].update(val)
        else:
            out[k] = val
    return out
"""
        fixed = f"""import copy
from dataclasses import dataclass

@dataclass(frozen=True)
class MergePair:
    base: dict
    override: dict

def _deep_merge(a: dict, b: dict) -> dict:
    out = copy.deepcopy(a)
    for k, val in b.items():
        if k in out and isinstance(out[k], dict) and isinstance(val, dict):
            out[k] = _deep_merge(out[k], val)
        else:
            out[k] = copy.deepcopy(val)
    return out

def apply_{mod}_merge(pair: MergePair) -> dict:
    return _deep_merge(pair.base, pair.override)
"""
        test_code = f"""from {pkg}.{mod}_merge import MergePair, apply_{mod}_merge

def test_deep_merge_no_mutation():
    base = {{"db": {{"host": "a", "opts": {{"ssl": True, "timeout": 5}}}}, "v": {v}}}
    over = {{"db": {{"opts": {{"timeout": 30}}}}}}
    merged = apply_{mod}_merge(MergePair(base, over))
    assert merged["db"]["opts"] == {{"ssl": True, "timeout": 30}}
    assert base["db"]["opts"]["timeout"] == 5
    merged["db"]["opts"]["ssl"] = False
    assert base["db"]["opts"]["ssl"] is True
"""
    return BenchTask(
        task_id=f"f08_deepmerge_{style}_v{v}",
        family="deep_merge_mutation",
        style=style,
        variant_idx=v,
        category="config_data",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 9. semver_compare
def _f09_semver(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_semver.py"
    test_f = f"tests/test_{mod}_semver_{v}.py"
    if style == "functional":
        fn = f"sort_{mod}_versions"
        buggy = f"""def {fn}(versions: list[str]) -> list[str]:
    return sorted(versions)
"""
        fixed = f"""def _key(ver: str) -> tuple:
    core, *pre = ver.lstrip("v").split("-", 1)
    nums = tuple(int(p) for p in core.split("."))
    is_release = 1 if not pre else 0
    return (nums, is_release, pre[0] if pre else "")

def {fn}(versions: list[str]) -> list[str]:
    return sorted(versions, key=_key)
"""
        test_code = f"""from {pkg}.{mod}_semver import {fn}

def test_semver_sort():
    raw = ["1.10.0", "1.2.0", "1.2.0-alpha", "2.0.0", "1.2.1"]
    assert {fn}(raw) == ["1.2.0-alpha", "1.2.0", "1.2.1", "1.10.0", "2.0.0"]
"""
    elif style == "oop_class":
        cn = _cls(mod, "VersionCatalog")
        buggy = f"""class {cn}:
    def order(self, versions: list[str]) -> list[str]:
        return sorted(versions)
"""
        fixed = f"""class {cn}:
    @staticmethod
    def _parse(ver: str) -> tuple:
        core, *pre = ver.lstrip("v").split("-", 1)
        nums = tuple(int(p) for p in core.split("."))
        return (nums, 1 if not pre else 0, pre[0] if pre else "")

    def order(self, versions: list[str]) -> list[str]:
        return sorted(versions, key=self._parse)
"""
        test_code = f"""from {pkg}.{mod}_semver import {cn}

def test_semver_sort():
    raw = ["1.10.0", "1.2.0", "1.2.0-alpha", "2.0.0", "1.2.1"]
    assert {cn}().order(raw) == ["1.2.0-alpha", "1.2.0", "1.2.1", "1.10.0", "2.0.0"]
"""
    else:
        buggy = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class ReleaseList:
    tags: list[str]

def rank_{mod}_releases(rel: ReleaseList) -> list[str]:
    return sorted(rel.tags)
"""
        fixed = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class ReleaseList:
    tags: list[str]

def _sem_key(ver: str) -> tuple:
    core, *pre = ver.lstrip("v").split("-", 1)
    nums = tuple(int(p) for p in core.split("."))
    return (nums, 1 if not pre else 0, pre[0] if pre else "")

def rank_{mod}_releases(rel: ReleaseList) -> list[str]:
    return sorted(rel.tags, key=_sem_key)
"""
        test_code = f"""from {pkg}.{mod}_semver import ReleaseList, rank_{mod}_releases

def test_semver_sort():
    raw = ["1.10.0", "1.2.0", "1.2.0-alpha", "2.0.0", "1.2.1"]
    assert rank_{mod}_releases(ReleaseList(raw)) == ["1.2.0-alpha", "1.2.0", "1.2.1", "1.10.0", "2.0.0"]
"""
    return BenchTask(
        task_id=f"f09_semver_{style}_v{v}",
        family="semver_compare",
        style=style,
        variant_idx=v,
        category="parsing_sorting",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 10. interval_merge
def _f10_interval_merge(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_windows.py"
    test_f = f"tests/test_{mod}_windows_{v}.py"
    if style == "functional":
        fn = f"collapse_{mod}_ranges"
        buggy = f"""def {fn}(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not ranges:
        return []
    merged = [ranges[0]]
    for start, end in ranges[1:]:
        prev_s, prev_e = merged[-1]
        if start < prev_e:
            merged[-1] = (prev_s, max(prev_e, end))
        else:
            merged.append((start, end))
    return merged
"""
        fixed = f"""def {fn}(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not ranges:
        return []
    ordered = sorted(ranges, key=lambda r: (r[0], r[1]))
    merged = [ordered[0]]
    for start, end in ordered[1:]:
        prev_s, prev_e = merged[-1]
        if start <= prev_e:
            merged[-1] = (prev_s, max(prev_e, end))
        else:
            merged.append((start, end))
    return merged
"""
        test_code = f"""from {pkg}.{mod}_windows import {fn}

def test_interval_merge():
    assert {fn}([(5, 7), (1, 3), (3, 5), (10, 12)]) == [(1, 7), (10, 12)]
    assert {fn}([]) == []
"""
    elif style == "oop_class":
        cn = _cls(mod, "WindowMerger")
        buggy = f"""class {cn}:
    def collapse(self, ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
        if not ranges:
            return []
        out = [ranges[0]]
        for s, e in ranges[1:]:
            ps, pe = out[-1]
            if s < pe:
                out[-1] = (ps, max(pe, e))
            else:
                out.append((s, e))
        return out
"""
        fixed = f"""class {cn}:
    def collapse(self, ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
        if not ranges:
            return []
        ordered = sorted(ranges, key=lambda r: (r[0], r[1]))
        out = [ordered[0]]
        for s, e in ordered[1:]:
            ps, pe = out[-1]
            if s <= pe:
                out[-1] = (ps, max(pe, e))
            else:
                out.append((s, e))
        return out
"""
        test_code = f"""from {pkg}.{mod}_windows import {cn}

def test_interval_merge():
    assert {cn}().collapse([(5, 7), (1, 3), (3, 5), (10, 12)]) == [(1, 7), (10, 12)]
    assert {cn}().collapse([]) == []
"""
    else:
        buggy = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class Span:
    start: int
    end: int

def merge_{mod}_spans(spans: list[Span]) -> list[Span]:
    if not spans:
        return []
    out = [spans[0]]
    for sp in spans[1:]:
        prev = out[-1]
        if sp.start < prev.end:
            out[-1] = Span(prev.start, max(prev.end, sp.end))
        else:
            out.append(sp)
    return out
"""
        fixed = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class Span:
    start: int
    end: int

def merge_{mod}_spans(spans: list[Span]) -> list[Span]:
    if not spans:
        return []
    ordered = sorted(spans, key=lambda s: (s.start, s.end))
    out = [ordered[0]]
    for sp in ordered[1:]:
        prev = out[-1]
        if sp.start <= prev.end:
            out[-1] = Span(prev.start, max(prev.end, sp.end))
        else:
            out.append(sp)
    return out
"""
        test_code = f"""from {pkg}.{mod}_windows import Span, merge_{mod}_spans

def test_interval_merge():
    spans = [Span(5, 7), Span(1, 3), Span(3, 5), Span(10, 12)]
    assert merge_{mod}_spans(spans) == [Span(1, 7), Span(10, 12)]
    assert merge_{mod}_spans([]) == []
"""
    return BenchTask(
        task_id=f"f10_interval_{style}_v{v}",
        family="interval_merge",
        style=style,
        variant_idx=v,
        category="algorithms",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 11. hmac_signature_verify
def _f11_hmac(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_hmac.py"
    test_f = f"tests/test_{mod}_hmac_{v}.py"
    if style == "functional":
        fn = f"verify_{mod}_sig"
        buggy = f"""import hashlib
import hmac

def {fn}(secret: bytes, body: bytes, header: str) -> bool:
    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
    return header == expected
"""
        fixed = f"""import hashlib
import hmac

def {fn}(secret: bytes, body: bytes, header: str) -> bool:
    if not isinstance(header, str) or not header.startswith("sha256="):
        return False
    provided = header[len("sha256="):].strip()
    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(provided, expected)
"""
        test_code = f"""import hashlib, hmac, inspect
from {pkg}.{mod}_hmac import {fn}

def test_hmac_verify():
    sec = b"sec_v{v}"
    body = b'{{"id":{v}}}'
    dig = hmac.new(sec, body, hashlib.sha256).hexdigest()
    assert {fn}(sec, body, f"sha256={{dig}}") is True
    assert {fn}(sec, body, dig) is False
    assert {fn}(sec, body, "sha256=" + "0" * 64) is False
    assert "compare_digest" in inspect.getsource({fn})
"""
    elif style == "oop_class":
        cn = _cls(mod, "WebhookVerifier")
        buggy = f"""import hashlib
import hmac

class {cn}:
    def __init__(self, secret: bytes) -> None:
        self.secret = secret

    def check(self, body: bytes, header: str) -> bool:
        expected = hmac.new(self.secret, body, hashlib.sha256).hexdigest()
        return header == expected
"""
        fixed = f"""import hashlib
import hmac

class {cn}:
    def __init__(self, secret: bytes) -> None:
        self.secret = secret

    def check(self, body: bytes, header: str) -> bool:
        if not isinstance(header, str) or not header.startswith("sha256="):
            return False
        provided = header[len("sha256="):].strip()
        expected = hmac.new(self.secret, body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(provided, expected)
"""
        test_code = f"""import hashlib, hmac, inspect
from {pkg}.{mod}_hmac import {cn}

def test_hmac_verify():
    sec = b"sec_v{v}"
    body = b'{{"id":{v}}}'
    dig = hmac.new(sec, body, hashlib.sha256).hexdigest()
    ver = {cn}(sec)
    assert ver.check(body, f"sha256={{dig}}") is True
    assert ver.check(body, dig) is False
    assert ver.check(body, "sha256=" + "0" * 64) is False
    assert "compare_digest" in inspect.getsource({cn}.check)
"""
    else:
        buggy = f"""import hashlib
import hmac
from dataclasses import dataclass

@dataclass(frozen=True)
class SignedEvent:
    body: bytes
    header: str

def validate_{mod}_event(secret: bytes, event: SignedEvent) -> bool:
    expected = hmac.new(secret, event.body, hashlib.sha256).hexdigest()
    return event.header == expected
"""
        fixed = f"""import hashlib
import hmac
from dataclasses import dataclass

@dataclass(frozen=True)
class SignedEvent:
    body: bytes
    header: str

def validate_{mod}_event(secret: bytes, event: SignedEvent) -> bool:
    if not isinstance(event.header, str) or not event.header.startswith("sha256="):
        return False
    provided = event.header[len("sha256="):].strip()
    expected = hmac.new(secret, event.body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(provided, expected)
"""
        test_code = f"""import hashlib, hmac, inspect
from {pkg}.{mod}_hmac import SignedEvent, validate_{mod}_event

def test_hmac_verify():
    sec = b"sec_v{v}"
    body = b'{{"id":{v}}}'
    dig = hmac.new(sec, body, hashlib.sha256).hexdigest()
    assert validate_{mod}_event(sec, SignedEvent(body, f"sha256={{dig}}")) is True
    assert validate_{mod}_event(sec, SignedEvent(body, dig)) is False
    assert validate_{mod}_event(sec, SignedEvent(body, "sha256=" + "0" * 64)) is False
    assert "compare_digest" in inspect.getsource(validate_{mod}_event)
"""
    return BenchTask(
        task_id=f"f11_hmac_{style}_v{v}",
        family="hmac_signature_verify",
        style=style,
        variant_idx=v,
        category="security_crypto",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 12. tz_aware_expiry
def _f12_tz_expiry(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_expiry.py"
    test_f = f"tests/test_{mod}_expiry_{v}.py"
    if style == "functional":
        fn = f"is_{mod}_expired"
        buggy = f"""from datetime import datetime

def {fn}(expires_at: datetime, now: datetime) -> bool:
    return now >= expires_at
"""
        fixed = f"""from datetime import datetime, timezone

def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

def {fn}(expires_at: datetime, now: datetime) -> bool:
    return _as_utc(now) >= _as_utc(expires_at)
"""
        test_code = f"""from datetime import datetime, timedelta, timezone
from {pkg}.{mod}_expiry import {fn}

def test_mixed_tz():
    naive_exp = datetime(2026, 6, 1, 12, 0, 0)
    aware_now = datetime(2026, 6, 1, 13, 0, 0, tzinfo=timezone.utc)
    aware_early = datetime(2026, 6, 1, 13, 0, 0, tzinfo=timezone(timedelta(hours=2)))
    assert {fn}(naive_exp, aware_now) is True
    assert {fn}(naive_exp, aware_early) is False
"""
    elif style == "oop_class":
        cn = _cls(mod, "LeaseChecker")
        buggy = f"""from datetime import datetime

class {cn}:
    def __init__(self, expires_at: datetime) -> None:
        self.expires_at = expires_at

    def expired(self, now: datetime) -> bool:
        return now >= self.expires_at
"""
        fixed = f"""from datetime import datetime, timezone

class {cn}:
    def __init__(self, expires_at: datetime) -> None:
        self.expires_at = expires_at

    @staticmethod
    def _utc(dt: datetime) -> datetime:
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)

    def expired(self, now: datetime) -> bool:
        return self._utc(now) >= self._utc(self.expires_at)
"""
        test_code = f"""from datetime import datetime, timedelta, timezone
from {pkg}.{mod}_expiry import {cn}

def test_mixed_tz():
    chk = {cn}(datetime(2026, 6, 1, 12, 0, 0))
    aware_now = datetime(2026, 6, 1, 13, 0, 0, tzinfo=timezone.utc)
    aware_early = datetime(2026, 6, 1, 13, 0, 0, tzinfo=timezone(timedelta(hours=2)))
    assert chk.expired(aware_now) is True
    assert chk.expired(aware_early) is False
"""
    else:
        buggy = f"""from dataclasses import dataclass
from datetime import datetime

@dataclass(frozen=True)
class TokenWindow:
    expires_at: datetime

def check_{mod}_expired(win: TokenWindow, now: datetime) -> bool:
    return now >= win.expires_at
"""
        fixed = f"""from dataclasses import dataclass
from datetime import datetime, timezone

@dataclass(frozen=True)
class TokenWindow:
    expires_at: datetime

def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)

def check_{mod}_expired(win: TokenWindow, now: datetime) -> bool:
    return _utc(now) >= _utc(win.expires_at)
"""
        test_code = f"""from datetime import datetime, timedelta, timezone
from {pkg}.{mod}_expiry import TokenWindow, check_{mod}_expired

def test_mixed_tz():
    win = TokenWindow(datetime(2026, 6, 1, 12, 0, 0))
    aware_now = datetime(2026, 6, 1, 13, 0, 0, tzinfo=timezone.utc)
    aware_early = datetime(2026, 6, 1, 13, 0, 0, tzinfo=timezone(timedelta(hours=2)))
    assert check_{mod}_expired(win, aware_now) is True
    assert check_{mod}_expired(win, aware_early) is False
"""
    return BenchTask(
        task_id=f"f12_tzexpiry_{style}_v{v}",
        family="tz_aware_expiry",
        style=style,
        variant_idx=v,
        category="datetime_tz",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 13. json_nan_sanitize (rare/recurring)
def _f13_json_nan(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_json.py"
    test_f = f"tests/test_{mod}_json_{v}.py"
    if style == "functional":
        fn = f"dump_{mod}_json"
        buggy = f"""import json

def {fn}(payload: dict) -> str:
    return json.dumps(payload)
"""
        fixed = f"""import json
import math
from typing import Any

def _clean(obj: Any) -> Any:
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if isinstance(obj, dict):
        return {{k: _clean(v) for k, v in obj.items()}}
    if isinstance(obj, list):
        return [_clean(x) for x in obj]
    return obj

def {fn}(payload: dict) -> str:
    return json.dumps(_clean(payload), allow_nan=False)
"""
        test_code = f"""import json
from {pkg}.{mod}_json import {fn}

def test_strict_json():
    raw = {{"score": float("nan"), "nested": [1.5, float("inf"), float("-inf")], "ok": {v}}}
    txt = {fn}(raw)
    assert "NaN" not in txt and "Infinity" not in txt
    assert json.loads(txt) == {{"score": None, "nested": [1.5, None, None], "ok": {v}}}
"""
    elif style == "oop_class":
        cn = _cls(mod, "JsonEncoder")
        buggy = f"""import json

class {cn}:
    def encode(self, payload: dict) -> str:
        return json.dumps(payload)
"""
        fixed = f"""import json
import math
from typing import Any

class {cn}:
    def _clean(self, obj: Any) -> Any:
        if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
            return None
        if isinstance(obj, dict):
            return {{k: self._clean(v) for k, v in obj.items()}}
        if isinstance(obj, list):
            return [self._clean(x) for x in obj]
        return obj

    def encode(self, payload: dict) -> str:
        return json.dumps(self._clean(payload), allow_nan=False)
"""
        test_code = f"""import json
from {pkg}.{mod}_json import {cn}

def test_strict_json():
    raw = {{"score": float("nan"), "nested": [1.5, float("inf"), float("-inf")], "ok": {v}}}
    txt = {cn}().encode(raw)
    assert "NaN" not in txt and "Infinity" not in txt
    assert json.loads(txt) == {{"score": None, "nested": [1.5, None, None], "ok": {v}}}
"""
    else:
        buggy = f"""import json
from dataclasses import dataclass

@dataclass(frozen=True)
class MetricEnvelope:
    data: dict

def serialize_{mod}_env(env: MetricEnvelope) -> str:
    return json.dumps(env.data)
"""
        fixed = f"""import json
import math
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class MetricEnvelope:
    data: dict

def _sanitize(obj: Any) -> Any:
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if isinstance(obj, dict):
        return {{k: _sanitize(v) for k, v in obj.items()}}
    if isinstance(obj, list):
        return [_sanitize(x) for x in obj]
    return obj

def serialize_{mod}_env(env: MetricEnvelope) -> str:
    return json.dumps(_sanitize(env.data), allow_nan=False)
"""
        test_code = f"""import json
from {pkg}.{mod}_json import MetricEnvelope, serialize_{mod}_env

def test_strict_json():
    raw = {{"score": float("nan"), "nested": [1.5, float("inf"), float("-inf")], "ok": {v}}}
    txt = serialize_{mod}_env(MetricEnvelope(raw))
    assert "NaN" not in txt and "Infinity" not in txt
    assert json.loads(txt) == {{"score": None, "nested": [1.5, None, None], "ok": {v}}}
"""
    return BenchTask(
        task_id=f"f13_jsonnan_{style}_v{v}",
        family="json_nan_sanitize",
        style=style,
        variant_idx=v,
        category="serialization",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 14. retry_backoff_cap
def _f14_backoff(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_retry.py"
    test_f = f"tests/test_{mod}_retry_{v}.py"
    if style == "functional":
        fn = f"calc_{mod}_backoff"
        buggy = f"""def {fn}(attempt: int, base_s: float = 0.5, max_s: float = 10.0) -> float:
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    return base_s * (2 ** attempt)
"""
        fixed = f"""def {fn}(attempt: int, base_s: float = 0.5, max_s: float = 10.0) -> float:
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    return min(max_s, base_s * (2 ** (attempt - 1)))
"""
        test_code = f"""import pytest
from {pkg}.{mod}_retry import {fn}

def test_backoff():
    assert {fn}(1, 0.5, 10.0) == 0.5
    assert {fn}(2, 0.5, 10.0) == 1.0
    assert {fn}(3, 0.5, 10.0) == 2.0
    assert {fn}(8, 0.5, 10.0) == 10.0
    with pytest.raises(ValueError):
        {fn}(0)
"""
    elif style == "oop_class":
        cn = _cls(mod, "RetryPolicy")
        buggy = f"""class {cn}:
    def __init__(self, base_s: float = 0.5, max_s: float = 10.0) -> None:
        self.base_s = base_s
        self.max_s = max_s

    def delay(self, attempt: int) -> float:
        if attempt < 1:
            raise ValueError("attempt must be >= 1")
        return self.base_s * (2 ** attempt)
"""
        fixed = f"""class {cn}:
    def __init__(self, base_s: float = 0.5, max_s: float = 10.0) -> None:
        self.base_s = base_s
        self.max_s = max_s

    def delay(self, attempt: int) -> float:
        if attempt < 1:
            raise ValueError("attempt must be >= 1")
        return min(self.max_s, self.base_s * (2 ** (attempt - 1)))
"""
        test_code = f"""import pytest
from {pkg}.{mod}_retry import {cn}

def test_backoff():
    pol = {cn}(0.5, 10.0)
    assert pol.delay(1) == 0.5
    assert pol.delay(2) == 1.0
    assert pol.delay(3) == 2.0
    assert pol.delay(8) == 10.0
    with pytest.raises(ValueError):
        pol.delay(0)
"""
    else:
        buggy = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class BackoffCfg:
    base_s: float = 0.5
    max_s: float = 10.0

def next_{mod}_delay(cfg: BackoffCfg, attempt: int) -> float:
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    return cfg.base_s * (2 ** attempt)
"""
        fixed = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class BackoffCfg:
    base_s: float = 0.5
    max_s: float = 10.0

def next_{mod}_delay(cfg: BackoffCfg, attempt: int) -> float:
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    return min(cfg.max_s, cfg.base_s * (2 ** (attempt - 1)))
"""
        test_code = f"""import pytest
from {pkg}.{mod}_retry import BackoffCfg, next_{mod}_delay

def test_backoff():
    cfg = BackoffCfg(0.5, 10.0)
    assert next_{mod}_delay(cfg, 1) == 0.5
    assert next_{mod}_delay(cfg, 2) == 1.0
    assert next_{mod}_delay(cfg, 3) == 2.0
    assert next_{mod}_delay(cfg, 8) == 10.0
    with pytest.raises(ValueError):
        next_{mod}_delay(cfg, 0)
"""
    return BenchTask(
        task_id=f"f14_backoff_{style}_v{v}",
        family="retry_backoff_cap",
        style=style,
        variant_idx=v,
        category="resilience",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 15. url_query_decode
def _f15_query_decode(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_query.py"
    test_f = f"tests/test_{mod}_query_{v}.py"
    if style == "functional":
        fn = f"parse_{mod}_query"
        buggy = f"""def {fn}(qs: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {{}}
    for part in qs.lstrip("?").split("&"):
        if "=" in part:
            k, val = part.split("=", 1)
            out[k] = [val]
    return out
"""
        fixed = f"""from urllib.parse import parse_qs

def {fn}(qs: str) -> dict[str, list[str]]:
    return parse_qs(qs.lstrip("?"), keep_blank_values=True)
"""
        test_code = f"""from {pkg}.{mod}_query import {fn}

def test_query_decode():
    res = {fn}("?q=hello+world&tag=a&tag=b%20c&empty=")
    assert res == {{"q": ["hello world"], "tag": ["a", "b c"], "empty": [""]}}
"""
    elif style == "oop_class":
        cn = _cls(mod, "QueryParser")
        buggy = f"""class {cn}:
    def parse(self, qs: str) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {{}}
        for part in qs.lstrip("?").split("&"):
            if "=" in part:
                k, val = part.split("=", 1)
                out[k] = [val]
        return out
"""
        fixed = f"""from urllib.parse import parse_qs

class {cn}:
    def parse(self, qs: str) -> dict[str, list[str]]:
        return parse_qs(qs.lstrip("?"), keep_blank_values=True)
"""
        test_code = f"""from {pkg}.{mod}_query import {cn}

def test_query_decode():
    res = {cn}().parse("?q=hello+world&tag=a&tag=b%20c&empty=")
    assert res == {{"q": ["hello world"], "tag": ["a", "b c"], "empty": [""]}}
"""
    else:
        buggy = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class RawQuery:
    text: str

def decode_{mod}_params(raw: RawQuery) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {{}}
    for part in raw.text.lstrip("?").split("&"):
        if "=" in part:
            k, val = part.split("=", 1)
            out[k] = [val]
    return out
"""
        fixed = f"""from dataclasses import dataclass
from urllib.parse import parse_qs

@dataclass(frozen=True)
class RawQuery:
    text: str

def decode_{mod}_params(raw: RawQuery) -> dict[str, list[str]]:
    return parse_qs(raw.text.lstrip("?"), keep_blank_values=True)
"""
        test_code = f"""from {pkg}.{mod}_query import RawQuery, decode_{mod}_params

def test_query_decode():
    res = decode_{mod}_params(RawQuery("?q=hello+world&tag=a&tag=b%20c&empty="))
    assert res == {{"q": ["hello world"], "tag": ["a", "b c"], "empty": [""]}}
"""
    return BenchTask(
        task_id=f"f15_query_{style}_v{v}",
        family="url_query_decode",
        style=style,
        variant_idx=v,
        category="web_parsing",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


# 16. slugify_normalize
def _f16_slugify(v: int, style: str) -> BenchTask:
    pkg, mod, _, _ = DOMAINS[v % len(DOMAINS)]
    target = f"{pkg}/{mod}_slug.py"
    test_f = f"tests/test_{mod}_slug_{v}.py"
    if style == "functional":
        fn = f"make_{mod}_slug"
        buggy = f"""def {fn}(text: str) -> str:
    return text.lower().replace(" ", "-")
"""
        fixed = f"""import re
import unicodedata

def {fn}(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", norm.lower())
    return slug.strip("-")
"""
        test_code = f"""from {pkg}.{mod}_slug import {fn}

def test_slugify():
    assert {fn}("  Café & Crème!!  ") == "cafe-creme"
    assert {fn}("Hello---World_{v}") == "hello-world-{v}"
"""
    elif style == "oop_class":
        cn = _cls(mod, "Slugger")
        buggy = f"""class {cn}:
    def build(self, text: str) -> str:
        return text.lower().replace(" ", "-")
"""
        fixed = f"""import re
import unicodedata

class {cn}:
    def build(self, text: str) -> str:
        norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
        slug = re.sub(r"[^a-z0-9]+", "-", norm.lower())
        return slug.strip("-")
"""
        test_code = f"""from {pkg}.{mod}_slug import {cn}

def test_slugify():
    s = {cn}()
    assert s.build("  Café & Crème!!  ") == "cafe-creme"
    assert s.build("Hello---World_{v}") == "hello-world-{v}"
"""
    else:
        buggy = f"""from dataclasses import dataclass

@dataclass(frozen=True)
class TitleInput:
    raw: str

def normalize_{mod}_slug(inp: TitleInput) -> str:
    return inp.raw.lower().replace(" ", "-")
"""
        fixed = f"""import re
import unicodedata
from dataclasses import dataclass

@dataclass(frozen=True)
class TitleInput:
    raw: str

def normalize_{mod}_slug(inp: TitleInput) -> str:
    norm = unicodedata.normalize("NFKD", inp.raw).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", norm.lower())
    return slug.strip("-")
"""
        test_code = f"""from {pkg}.{mod}_slug import TitleInput, normalize_{mod}_slug

def test_slugify():
    assert normalize_{mod}_slug(TitleInput("  Café & Crème!!  ")) == "cafe-creme"
    assert normalize_{mod}_slug(TitleInput("Hello---World_{v}")) == "hello-world-{v}"
"""
    return BenchTask(
        task_id=f"f16_slug_{style}_v{v}",
        family="slugify_normalize",
        style=style,
        variant_idx=v,
        category="text_normalization",
        target_file=target,
        test_file=test_f,
        repo_files={f"{pkg}/__init__.py": "", target: buggy, test_f: test_code},
        reference_fix=fixed,
    )


FAMILY_BUILDERS: Dict[str, Callable[[int, str], BenchTask]] = {
    "pagination_offset": _f01_pagination,
    "lru_eviction": _f02_lru,
    "sliding_window_rate_limit": _f03_rate_limit,
    "currency_rounding": _f04_currency,
    "csv_formula_escape": _f05_csv_escape,
    "path_traversal_guard": _f06_path_guard,
    "mutable_default_bucket": _f07_mutable_default,
    "deep_merge_mutation": _f08_deep_merge,
    "semver_compare": _f09_semver,
    "interval_merge": _f10_interval_merge,
    "hmac_signature_verify": _f11_hmac,
    "tz_aware_expiry": _f12_tz_expiry,
    "json_nan_sanitize": _f13_json_nan,
    "retry_backoff_cap": _f14_backoff,
    "url_query_decode": _f15_query_decode,
    "slugify_normalize": _f16_slugify,
}

RECURRING_FAMILIES = list(FAMILY_BUILDERS.keys())[:12]
RARE_FAMILIES = list(FAMILY_BUILDERS.keys())[12:]


def build_schedule(rounds: int = 12, agents_per_round: int = 10, seed: int = 20261223) -> List[List[BenchTask]]:
    """
    Build a deterministic multi-style schedule of (rounds * agents_per_round) tasks.
    - 12 recurring families (~87% of tasks), rotating evenly across all 3 coding styles.
    - 4 rare families (~13% of tasks), appearing 3-5 times total.
    """
    rng = random.Random(seed)
    total = rounds * agents_per_round
    rare_count = max(4, round(total * 0.133))
    rec_count = total - rare_count

    family_pool: List[Tuple[str, bool]] = []
    for i in range(rec_count):
        family_pool.append((RECURRING_FAMILIES[i % len(RECURRING_FAMILIES)], True))
    for i in range(rare_count):
        family_pool.append((RARE_FAMILIES[i % len(RARE_FAMILIES)], False))
    rng.shuffle(family_pool)

    fam_counter: Dict[str, int] = {}
    schedule: List[List[BenchTask]] = []
    idx = 0
    for _r in range(rounds):
        row: List[BenchTask] = []
        for _a in range(agents_per_round):
            fam, is_rec = family_pool[idx]
            idx += 1
            v = fam_counter.get(fam, 0)
            fam_counter[fam] = v + 1
            style = STYLES[v % len(STYLES)]
            task = FAMILY_BUILDERS[fam](v, style)
            task.is_recurring = is_rec
            row.append(task)
        schedule.append(row)
    return schedule


FAMILY_TICKETS = {
    "pagination_offset": "Bug: 1-indexed pagination is off by one page (page 1 skips first page). Validate page >= 1 and size > 0.",
    "lru_eviction": "Bug: Cache does not refresh key recency on get() or updating an existing key, evicting recently used entries. Validate capacity > 0.",
    "sliding_window_rate_limit": "Bug: Sliding-window rate limiter miscounts expired timestamps and allows max_hits + 1 requests in window_s.",
    "currency_rounding": "Bug: Binary float math causes rounding drift. Use Decimal with exact ROUND_HALF_UP to 2 decimal places.",
    "csv_formula_escape": "Bug: CSV cell sanitizer only escapes leading =, missing +, -, @, tab, CR and leading-space-prefixed formula cells.",
    "path_traversal_guard": "Bug: Naive string prefix check allows ../ and sibling-directory path traversal. Resolve canonical paths and verify containment.",
    "mutable_default_bucket": "Bug: Shared mutable default list leaks items across independent calls/instances.",
    "deep_merge_mutation": "Bug: Shallow copy in config merge mutates caller nested dicts and does not recursively deep-merge nested dicts.",
    "semver_compare": "Bug: Versions are sorted lexicographically instead of numeric SemVer (major, minor, patch) with prerelease tags before release.",
    "interval_merge": "Bug: Interval merger fails on unsorted input and does not merge touching intervals where next.start == prev.end.",
    "hmac_signature_verify": "Bug: Webhook HMAC verifier ignores required sha256= prefix and uses == instead of constant-time hmac.compare_digest.",
    "tz_aware_expiry": "Bug: Comparing naive and timezone-aware datetimes raises TypeError; normalize naive datetimes as UTC before comparing.",
    "json_nan_sanitize": "Bug: Non-finite floats (NaN, Infinity, -Infinity) produce non-standard JSON; replace them recursively with None and use allow_nan=False.",
    "retry_backoff_cap": "Bug: Exponential backoff uses 2**attempt instead of 2**(attempt-1) and fails to cap delay at max_s.",
    "url_query_decode": "Bug: Query string parser drops repeated keys, does not decode + or %20, and mishandles empty values.",
    "slugify_normalize": "Bug: Slugifier fails to strip Unicode diacritics (NFKD->ASCII), collapse non-alphanumeric runs to single -, and strip leading/trailing -.",
}
