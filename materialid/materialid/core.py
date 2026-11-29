"""materialid 核心 API（仅标准库）。

位域打包布局（可通过 :meth:`MaterialId.layout` 导出）::

    packed = (mid << FLAGS_BITS) | flags

- 低 ``FLAGS_BITS`` 位：标记位（bit 0 为透明标记）
- 高 ``MID_BITS`` 位：材质 ID

解析式 ``mid * 2**FLAGS_BITS + flags`` 与打包结果完全一致（误差 0 <= 1e-12）。
"""

__all__ = [
    "MaterialId",
    "MaterialIdError",
    "InvalidMaterialIdError",
    "InvalidFlagsError",
    "InvalidPackedValueError",
    "InvalidBufferError",
]


class MaterialIdError(ValueError):
    """materialid 所有非法输入错误的基类（本身是 ValueError）。"""


class InvalidMaterialIdError(MaterialIdError):
    """非法材质 ID（类型或取值范围不符）。"""


class InvalidFlagsError(MaterialIdError):
    """非法标记（类型或取值范围不符）。"""


class InvalidPackedValueError(MaterialIdError):
    """非法打包值。"""


class InvalidBufferError(MaterialIdError):
    """非法像素缓冲。"""


class MaterialId:
    """材质 ID 缓冲：位域打包 / 解包、去重压缩重映射、分桶统计。"""

    FLAGS_BITS = 4
    MID_BITS = 27

    FLAGS_MASK = (1 << FLAGS_BITS) - 1
    MAX_FLAGS = FLAGS_MASK
    MAX_MID = (1 << MID_BITS) - 1
    MAX_PACKED = (MAX_MID << FLAGS_BITS) | FLAGS_MASK

    TRANSPARENT_BIT = 0

    # ------------------------------------------------------------------
    # 布局导出
    # ------------------------------------------------------------------
    def layout(self):
        """导出位域布局（与解析式 pack == (mid << flags_bits) | flags 一致）。"""
        return {
            "mid_bits": self.MID_BITS,
            "flags_bits": self.FLAGS_BITS,
            "mid_shift": self.FLAGS_BITS,
            "mid_mask": self.MAX_MID,
            "flags_mask": self.FLAGS_MASK,
            "max_mid": self.MAX_MID,
            "max_flags": self.MAX_FLAGS,
            "max_packed": self.MAX_PACKED,
            "transparent_bit": self.TRANSPARENT_BIT,
            "formula": "packed = (mid << flags_bits) | flags",
        }

    # ------------------------------------------------------------------
    # 校验
    # ------------------------------------------------------------------
    def _check_mid(self, mid):
        if type(mid) is not int or not 0 <= mid <= self.MAX_MID:
            raise InvalidMaterialIdError(
                "非法材质 ID: %r（须为 [0, %d] 内的整数）" % (mid, self.MAX_MID)
            )
        return mid

    def _check_flags(self, flags):
        if type(flags) is not int or not 0 <= flags <= self.MAX_FLAGS:
            raise InvalidFlagsError(
                "非法标记: %r（须为 [0, %d] 内的整数）" % (flags, self.MAX_FLAGS)
            )
        return flags

    # ------------------------------------------------------------------
    # 打包 / 解包
    # ------------------------------------------------------------------
    def pack(self, mid, flags):
        """把材质 ID 与标记打包为一个 int（位域布局见 layout()）。"""
        self._check_mid(mid)
        self._check_flags(flags)
        return (mid << self.FLAGS_BITS) | flags

    def unpack(self, v):
        """解包打包值，返回 (mid, flags)；与 pack 往返无损。"""
        if type(v) is not int or not 0 <= v <= self.MAX_PACKED:
            raise InvalidPackedValueError(
                "非法打包值: %r（须为 [0, %d] 内的整数）" % (v, self.MAX_PACKED)
            )
        return (v >> self.FLAGS_BITS, v & self.FLAGS_MASK)

    def transparent(self, flags):
        """透明标记：flags 的 bit 0。"""
        self._check_flags(flags)
        return bool(flags & (1 << self.TRANSPARENT_BIT))

    # ------------------------------------------------------------------
    # 去重压缩重映射
    # ------------------------------------------------------------------
    def remap(self, ids):
        """对 ID 序列去重压缩，按首次出现顺序重映射为 0..k-1。

        返回 ``(remapped, forward, inverse)``：

        - ``remapped``：与 ``ids`` 等长的压缩索引列表
        - ``forward``：原始 ID -> 压缩索引（dict）
        - ``inverse``：压缩索引 -> 原始 ID（list），
          逆映射往返无损：``inverse[forward[i]] == i``
        """
        check = self._check_mid
        forward = {}
        remapped = []
        append = remapped.append
        for i in ids:
            check(i)
            idx = forward.get(i)
            if idx is None:
                idx = len(forward)
                forward[i] = idx
            append(idx)
        inverse = [0] * len(forward)
        for k, v in forward.items():
            inverse[v] = k
        return remapped, forward, inverse

    def compress(self, ids):
        """去重压缩：按首次出现顺序返回唯一 ID 列表（即 remap 的 inverse）。"""
        return self.remap(ids)[2]

    # ------------------------------------------------------------------
    # 分桶
    # ------------------------------------------------------------------
    def buckets(self, buf):
        """按 (材质 ID, 透明标记) 对二维像素缓冲分桶计数。

        ``buf`` 为打包像素值的非空二维序列（行序列，每行是 int 像素序列）；
        不修改输入。返回 dict：键为 ``(mid, transparent)``，按先材质、
        再透明标记稳定升序排列；值为像素数，各桶之和等于总像素数。
        """
        if buf is None or len(buf) == 0:
            raise InvalidBufferError("非法像素缓冲: 空缓冲")
        shift = self.FLAGS_BITS
        fmask = self.FLAGS_MASK
        tmask = 1 << self.TRANSPARENT_BIT
        max_packed = self.MAX_PACKED
        counts = {}
        get = counts.get
        for row in buf:
            try:
                it = iter(row)
            except TypeError as e:
                raise InvalidBufferError(
                    "非法像素缓冲: 行 %r 不可迭代" % (row,)
                ) from e
            for v in it:
                if type(v) is not int or not 0 <= v <= max_packed:
                    raise InvalidPackedValueError(
                        "非法打包像素值: %r（须为 [0, %d] 内的整数）"
                        % (v, max_packed)
                    )
                key = (v >> shift, bool((v & fmask) & tmask))
                counts[key] = get(key, 0) + 1
        if not counts:
            raise InvalidBufferError("非法像素缓冲: 无像素")
        return dict(sorted(counts.items()))
