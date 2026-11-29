"""virtualtex：虚拟纹理页表 + 反馈驱动驻留（仅标准库）。

页表
----
页表项以 ``(mip, x, y)`` 三元组标识（mip 级别与该级别的 tile 坐标）。
``index`` 用 Cantor 配对函数把三元组编码为 ``[0, +inf)`` 内的单个整数::

    index(mip, x, y) = pair(mip, pair(x, y))

Cantor 配对是自然数到自然数的双射，因此：

* ``unindex(index(mip, x, y)) == (mip, x, y)`` 对任意合法三元组**精确**
  成立（整数往返误差为 0，远小于 1e-12）；
* 不同三元组绝不会压缩到同一个页表索引。

反馈与驻留
----------
``feedback(requests)`` 对一次采样的请求序列做直方图统计，返回
``{(mip, x, y): 采样次数}``。每个样本恰好使对应页的计数加一，因此
``sum(result.values()) == len(requests)`` 精确成立（误差 0 ≤ 1e-12）。

被请求的页同时进入驻留集合，并累计访问频次；驻留页数超过预算时，
按访问频次从低到高淘汰（LFU）。频次相同的页按最近使用时钟（LRU，
即更久未被请求者先淘汰）打破平局；排序键全为整数，因此同序列重复
运行得到完全相同的驻留集合与淘汰序列。``evict()`` 返回最近一次反馈
触发的淘汰页列表（按淘汰顺序）；``eviction_order()`` 给出按同一优先级
排序的当前驻留页视图。

错误
----
所有可预期错误都继承 ``ValueError``，同时按类型区分，调用方既可按
类型捕获也可按消息辨别：

* :class:`InvalidPageSizeError` —— 非法页尺寸；
* :class:`InvalidBudgetError` —— 非法驻留预算；
* :class:`InvalidPageKeyError` —— 非法 ``(mip, x, y)`` 坐标；
* :class:`InvalidPageIndexError` —— 非法页表索引；
* :class:`InvalidFeedbackError` —— 非法反馈请求序列。
"""

import math
import threading
from collections import OrderedDict

__all__ = [
    "VirtualTex",
    "VirtualTexError",
    "InvalidPageSizeError",
    "InvalidBudgetError",
    "InvalidPageKeyError",
    "InvalidPageIndexError",
    "InvalidFeedbackError",
]


# ---------------------------------------------------------------------------
# 错误类型：均为 ValueError 子类，且类型互不相同，便于区分具体错误。
# ---------------------------------------------------------------------------


class VirtualTexError(ValueError):
    """virtualtex 所有可预期错误的基类。"""

    kind = "virtualtex"


class InvalidPageSizeError(VirtualTexError):
    """非法页尺寸（不是正整数）。"""

    kind = "page_size"


class InvalidBudgetError(VirtualTexError):
    """非法驻留页预算（不是正整数）。"""

    kind = "budget"


class InvalidPageKeyError(VirtualTexError):
    """非法页坐标 ``(mip, x, y)``（非整数、布尔值或负数）。"""

    kind = "page_key"


class InvalidPageIndexError(VirtualTexError):
    """非法页表索引（非整数、布尔值或负数）。"""

    kind = "page_index"


class InvalidFeedbackError(VirtualTexError):
    """非法反馈请求序列（不是可迭代的 ``(mip, x, y)`` 三元组序列）。"""

    kind = "feedback"


# ---------------------------------------------------------------------------
# 参数校验
# ---------------------------------------------------------------------------


def _is_int(value):
    """判断是否为整数坐标：接受 int（排除 bool）以及取值为整数的有限浮点。

    浮点坐标只要 ``float(v).is_integer()`` 为真（且非 NaN/Inf）即视为
    合法整数坐标，例如 ``3.0``；``3.5``、``nan``、``inf`` 一律拒绝。
    这样调用方从浮点管线里带出的整数值不会因表示形式被误判。
    """
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value) and value.is_integer()
    return False


def _require_page_size(value):
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise InvalidPageSizeError(
            "page size must be a positive integer, got %r" % (value,)
        )
    return int(value)


def _require_budget(value):
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise InvalidBudgetError(
            "budget must be a positive integer, got %r" % (value,)
        )
    return int(value)


def _require_coord(value, name):
    """校验单个页坐标为非负整数，并归一化为 int。

    布尔值、非整数值的浮点（含 NaN/Inf）、字符串等一律拒绝；非有限
    输入因此与普通非法输入一样以 ``InvalidPageKeyError`` 汇报。
    """
    if not _is_int(value) or value < 0:
        raise InvalidPageKeyError(
            "page coordinate %s must be a non-negative integer, got %r"
            % (name, value)
        )
    return int(value)


def _require_page_key(mip, x, y):
    return (
        _require_coord(mip, "mip"),
        _require_coord(x, "x"),
        _require_coord(y, "y"),
    )


def _require_page_index(value):
    if not _is_int(value) or value < 0:
        raise InvalidPageIndexError(
            "page table index must be a non-negative integer, got %r"
            % (value,)
        )
    return int(value)


# ---------------------------------------------------------------------------
# Cantor 配对：自然数对 <-> 自然数的双射
# ---------------------------------------------------------------------------


def _pair(a, b):
    """Cantor 配对 ``(a, b) -> (a+b)(a+b+1)/2 + b``。"""
    s = a + b
    return s * (s + 1) // 2 + b


def _unpair(z):
    """``_pair`` 的逆映射，返回 ``(a, b)`` 使 ``_pair(a, b) == z``。"""
    w = (math.isqrt(8 * z + 1) - 1) // 2
    triangular = w * (w + 1) // 2
    b = z - triangular
    a = w - b
    return a, b


# ---------------------------------------------------------------------------
# 主类
# ---------------------------------------------------------------------------


class VirtualTex:
    """虚拟纹理页表与反馈驱动的页驻留管理。

    参数
    ----
    page:
        页尺寸（像素边长），正整数。页尺寸只影响调用方如何解释 tile，
        页表双射本身与页尺寸无关。
    budget:
        每帧可驻留的最大页数（正整数）。
    """

    def __init__(self, page, budget):
        self._page = _require_page_size(page)
        self._budget = _require_budget(budget)

        # 驻留页集合，保持进入驻留集合的先后（用于稳定输出）。
        self._resident = OrderedDict()
        # 所有被请求过的页 -> 累计采样数（不随淘汰清零），因此
        # ``sum(frequencies().values()) == samples()`` 恒成立。
        self._freq = {}
        # 页 -> 最近一次被请求的逻辑时钟（用于频次相同时的 LRU 平局）。
        self._last_used = {}
        self._clock = 0
        self._last_evicted = []
        self._samples = 0
        self._lock = threading.Lock()

    # -- 只读属性 ---------------------------------------------------------
    @property
    def page(self):
        """页尺寸（像素边长）。"""
        return self._page

    @property
    def budget(self):
        """驻留页预算。"""
        return self._budget

    def __repr__(self):  # pragma: no cover - 调试辅助
        return "VirtualTex(page=%d, budget=%d)" % (self._page, self._budget)

    # -- 页表双射 ---------------------------------------------------------
    def index(self, mip, x, y):
        """把页坐标 ``(mip, x, y)`` 编码为页表索引（非负整数）。

        编码为 Cantor 双射，确定性且无碰撞；非法坐标（负数、布尔值、
        非整数，包括 NaN/Inf 等浮点值）抛出 :class:`InvalidPageKeyError`。
        """
        mip, x, y = _require_page_key(mip, x, y)
        return _pair(mip, _pair(x, y))

    def unindex(self, index):
        """把页表索引解码回 ``(mip, x, y)``，是 :meth:`index` 的精确逆映射。"""
        index = _require_page_index(index)
        mip, inner = _unpair(index)
        x, y = _unpair(inner)
        return (mip, x, y)

    # -- 反馈统计与驻留 ---------------------------------------------------
    def _iter_requests(self, requests):
        """把反馈输入统一展开为 ``(key, 本样本占比)`` 的元素序列。

        支持三种形式，均严格校验：

        * 单个 ``(mip, x, y)`` 三元组 —— 视为一次采样；
        * ``(mip, x, y)`` 三元组的可迭代序列 —— 每个元素一次采样；
        * ``{(mip, x, y): 次数}`` 字典 —— 已聚合的采样计数，次数为正整数。
        """
        # 单个三元组：三个分量都是坐标标量。
        if (
            isinstance(requests, tuple)
            and len(requests) == 3
            and all(not isinstance(part, (tuple, list, dict)) for part in requests)
        ):
            return [(_require_page_key(*requests), 1)]

        if isinstance(requests, dict):
            pairs = []
            for key, count in requests.items():
                if not isinstance(key, (tuple, list)) or len(key) != 3:
                    raise InvalidFeedbackError(
                        "invalid feedback entry %r: expected (mip, x, y)"
                        % (key,)
                    )
                if not _is_int(count) or count <= 0:
                    raise InvalidFeedbackError(
                        "invalid feedback count for %r: %r (must be a "
                        "positive integer)" % (key, count)
                    )
                pairs.append((_require_page_key(*key), int(count)))
            return pairs

        if isinstance(requests, (str, bytes)):
            raise InvalidFeedbackError(
                "feedback requests must be an iterable of (mip, x, y) "
                "tuples, got %r" % (type(requests).__name__,)
            )
        try:
            iterator = iter(requests)
        except TypeError:
            raise InvalidFeedbackError(
                "feedback requests must be iterable, got %r" % (requests,)
            ) from None

        pairs = []
        for item in iterator:
            if isinstance(item, (str, bytes)):
                raise InvalidFeedbackError(
                    "invalid feedback request %r: expected (mip, x, y)"
                    % (item,)
                )
            try:
                parts = tuple(item)
            except TypeError:
                raise InvalidFeedbackError(
                    "invalid feedback request %r: expected (mip, x, y)"
                    % (item,)
                ) from None
            if len(parts) != 3:
                raise InvalidFeedbackError(
                    "invalid feedback request %r: expected 3 coordinates"
                    % (item,)
                )
            pairs.append((_require_page_key(parts[0], parts[1], parts[2]), 1))
        return pairs

    def feedback(self, requests):
        """统计一次采样的页访问次数，并把被请求页纳入驻留管理。

        返回 ``{(mip, x, y): 次数}``。每个样本恰好计一次，因此返回字典
        的所有计数之和精确等于采样数（误差 0 ≤ 1e-12）。

        ``requests`` 可以是 ``(mip, x, y)`` 三元组的序列（每个元素一次
        采样）、单个三元组（一次采样），或 ``{(mip, x, y): 次数}`` 的
        预聚合字典。

        被请求页的累计频次按本次采样数增加并纳入驻留集合；若纳入后驻留
        页数超过预算，则按累计频次升序淘汰，频次相同按最近使用时钟
        （更久未被请求者先淘汰，LRU）。由于淘汰总是先挑频次最低者，
        上一帧仍被频繁访问的页不会被本帧偶发一次的新页挤掉；只有频次
        相同时才按最近使用先后决定。非法请求在任何状态改动之前抛出。
        """
        pairs = self._iter_requests(requests)

        counts = {}
        total = 0
        for key, multiplicity in pairs:
            counts[key] = counts.get(key, 0) + multiplicity
            total += multiplicity

        if not counts:
            # 空采样：不改动驻留状态，返回空字典。
            return counts

        with self._lock:
            freq = self._freq
            resident = self._resident
            for key, count in counts.items():
                freq[key] = freq.get(key, 0) + count
                self._clock += count
                self._last_used[key] = self._clock
                resident[key] = True
            self._samples += total
            self._last_evicted = self._evict_locked()
        return counts

    def _evict_locked(self):
        """把驻留页数压回预算并返回本次淘汰的页（按淘汰顺序）。

        调用方必须持有锁。排序键为 ``(累计频次, 最近使用时钟)`` 升序：
        频次最低者先淘汰，频次相同则最久未被请求（LRU）者先淘汰。
        所有键均为整数，排序完全确定，同序列重复运行结果一致。
        """
        over = len(self._resident) - self._budget
        if over <= 0:
            return []
        freq = self._freq
        last = self._last_used
        victims = sorted(
            self._resident, key=lambda key: (freq[key], last[key])
        )[:over]
        for key in victims:
            del self._resident[key]
        return victims

    def evict(self):
        """返回最近一次 :meth:`feedback` 淘汰的页，按淘汰顺序排列。

        淘汰顺序即累计频次升序；频次相同则最近更久未被请求（LRU）者
        在前。列表元素为 ``(mip, x, y)`` 三元组；最近一次反馈未触发
        淘汰（驻留页数仍在预算内）时返回空列表。返回值是新 ``list``，
        调用方修改它不会影响对象状态。
        """
        with self._lock:
            return list(self._last_evicted)

    def eviction_order(self):
        """按淘汰优先级排列的当前驻留页（最该淘汰者在前）。

        以 ``(累计频次, 最近使用时钟)`` 升序、稳定排序，最多返回
        ``budget`` 项。这是 :meth:`feedback` 在超预算时采用的同一顺序，
        可作为淘汰策略的只读视图。
        """
        with self._lock:
            freq = self._freq
            last = self._last_used
            ranked = sorted(
                self._resident, key=lambda key: (freq[key], last[key])
            )
            return ranked[: self._budget]

    def resident(self):
        """当前驻留页数（int，恒不超过预算）。"""
        with self._lock:
            return len(self._resident)

    def resident_pages(self):
        """当前驻留页的 ``(mip, x, y)`` 列表（按进入驻留集合的先后）。"""
        with self._lock:
            return list(self._resident)

    def frequency(self, mip, x, y):
        """页 ``(mip, x, y)`` 的累计访问频次（含已淘汰页）；从未请求为 0。"""
        key = _require_page_key(mip, x, y)
        with self._lock:
            return self._freq.get(key, 0)

    def frequencies(self):
        """全部被请求过的页的 ``{页: 累计频次}`` 副本（含已淘汰页）。

        各项之和恒等于 :meth:`samples`（误差 0 ≤ 1e-12），因此可直接
        用于校验「页访问频次与采样数一致」。
        """
        with self._lock:
            return dict(self._freq)

    def resident_frequencies(self):
        """仅当前驻留页的 ``{页: 累计频次}`` 副本。"""
        with self._lock:
            freq = self._freq
            return {key: freq[key] for key in self._resident}

    def samples(self):
        """自构造以来累计接收的反馈样本数（int）。"""
        with self._lock:
            return self._samples
