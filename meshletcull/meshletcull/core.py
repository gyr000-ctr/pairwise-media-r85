"""meshletcull 核心 API：球锥包围 + 背面锥测试（仅使用 Python 标准库）。

数学约定
--------
- 法线锥：单位法线集合在单位球面上的最小包围球冠（normal cone），
  锥轴 ``axis`` 为单位向量，``alpha`` 为锥半角（弧度）。求解方式：

  1. 取单位法线之和的方向（mean axis），按其点积挑选最"极端"的少数
     法线构成小子集；
  2. 在子集上用增量 LP-type 算法求精确最小锥（边界为 1/2/3 个点）；
  3. 校验该锥包围**全部**法线：若成立则它就是全局最小锥
     （全集中最小锥不小于子集最小锥，而包围性给出不大于，故相等），
     否则倍增子集重试；
  4. 半角可能超过 pi/2（法线跨越半球）时增量法的基交换性质失效，
     此时回退到对 1/2/3 边界点候选的解析穷举，结果仍精确。

- 包围球：球心取顶点质心，半径取顶点到质心的最大距离。
- 背面锥剔除：视点在球内时保守地不剔除；球外时，令
  ``beta = asin(r / dist)``（视线方向相对球心方向的最大张角），当
  ``angle(axis, eye - center) >= pi/2 + alpha + beta`` 时片内任一
  （法线, 顶点）组合均背向视点，方可剔除。该判定与逐三角形背面测试
  一致且保持保守（绝不会剔除可见片）。
"""

import math
from heapq import nsmallest

_sqrt = math.sqrt
_acos = math.acos
_asin = math.asin
_sin = math.sin
_isfinite = math.isfinite

# 点积比较容差（弧度影响同量级，远小于题目给定的 1e-9）
_EPS = 1e-12
# 极端法线子集的初始大小
_SUBSET = 10


class MeshletError(ValueError):
    """网格片数据非法的基类（仍是 ValueError，可被 except ValueError 捕获）。"""


class EmptyMeshletError(MeshletError):
    """空网格片（顶点或法线列表为空）。"""


class InvalidVectorError(MeshletError):
    """向量维度不为 3 或分量不是有限浮点数（含 NaN/Inf）。"""


class ZeroNormalError(MeshletError):
    """零长度法线，无法构造法线锥。"""


class InvalidViewError(MeshletError):
    """视点向量非法。"""


def _read_vec(v, exc=InvalidVectorError):
    """校验并读取一个三维有限浮点向量，返回 (x, y, z) 浮点元组。"""
    try:
        if len(v) != 3:
            raise exc("向量必须是三维的: %r" % (v,))
        x = float(v[0])
        y = float(v[1])
        z = float(v[2])
    except exc:
        raise
    except (TypeError, IndexError, ValueError):
        raise exc("向量分量无法解析为有限浮点数: %r" % (v,))
    if not (_isfinite(x) and _isfinite(y) and _isfinite(z)):
        raise exc("向量分量必须有限（不允许 NaN/Inf）: %r" % (v,))
    return x, y, z


def _perpendicular(px, py, pz):
    """返回一个与单位向量 p 垂直的单位向量。"""
    if abs(pz) < 0.9:
        # cross(p, (0, 0, 1)) = (py, -px, 0)
        x, y = py, -px
        ln = _sqrt(x * x + y * y)
        return x / ln, y / ln, 0.0
    # cross(p, (1, 0, 0)) = (0, pz, -py)
    y, z = pz, -py
    ln = _sqrt(y * y + z * z)
    return 0.0, y / ln, z / ln


def _cone2(px, py, pz, qx, qy, qz):
    """由两个边界单位向量求最小包围锥，返回 (ax, ay, az, cos_alpha)。

    锥轴取两向量和的归一化方向（角平分方向）；半角由两点到该轴的
    最大偏差决定（对跖退化时取 0 即 alpha=pi/2）。
    """
    sx, sy, sz = px + qx, py + qy, pz + qz
    sl = _sqrt(sx * sx + sy * sy + sz * sz)
    if sl < _EPS:
        ax, ay, az = _perpendicular(px, py, pz)
        return ax, ay, az, 0.0
    ax, ay, az = sx / sl, sy / sl, sz / sl
    cp = ax * px + ay * py + az * pz
    cq = ax * qx + ay * qy + az * qz
    c = cp if cp < cq else cq
    if c > 1.0:
        c = 1.0
    elif c < -1.0:
        c = -1.0
    return ax, ay, az, c


def _cone3(px, py, pz, qx, qy, qz, rx, ry, rz):
    """由三个边界单位向量求最小包围锥，返回 (ax, ay, az, cos_alpha)。

    非退化时三点确定一个过原点的平面，其单位法向量使三点到轴的点积
    相等，即三点同处锥边界；法向量有 ± 两个方向，取与三点最小点积
    较大（锥较紧）的一个，天然支持半角 > pi/2（原点落入三点凸包）。
    退化（三点共大圆/共线）时枚举各点对锥，取最紧者。
    """
    ux, uy, uz = qx - px, qy - py, qz - pz
    vx, vy, vz = rx - px, ry - py, rz - pz
    mx = uy * vz - uz * vy
    my = uz * vx - ux * vz
    mz = ux * vy - uy * vx
    ml = _sqrt(mx * mx + my * my + mz * mz)

    best_c = -2.0
    bx = by = bz = 0.0

    if ml >= _EPS:
        nx, ny, nz = mx / ml, my / ml, mz / ml
        for sgn in (1.0, -1.0):
            ax, ay, az = sgn * nx, sgn * ny, sgn * nz
            d = ax * px + ay * py + az * pz
            t = ax * qx + ay * qy + az * qz
            if t < d:
                d = t
            t = ax * rx + ay * ry + az * rz
            if t < d:
                d = t
            if d > best_c:
                best_c, bx, by, bz = d, ax, ay, az
    else:
        ax, ay, az, c = _cone2(px, py, pz, qx, qy, qz)
        if c > best_c:
            best_c, bx, by, bz = c, ax, ay, az
        ax, ay, az, c = _cone2(px, py, pz, rx, ry, rz)
        if c > best_c:
            best_c, bx, by, bz = c, ax, ay, az
        ax, ay, az, c = _cone2(qx, qy, qz, rx, ry, rz)
        if c > best_c:
            best_c, bx, by, bz = c, ax, ay, az

    if best_c > 1.0:
        best_c = 1.0
    elif best_c < -1.0:
        best_c = -1.0
    return bx, by, bz, best_c


def _lp_cone(xs, ys, zs, ids):
    """对索引子集 ``ids`` 上的单位法线求增量最小包围锥。

    返回 ``(ax, ay, az, cos_alpha)``。窄锥（点集含于某开半球）时精确；
    跨越半球时可能非最优，由调用方的包围校验与穷举回退兜底。
    """
    i0 = ids[0]
    ax, ay, az = xs[i0], ys[i0], zs[i0]
    ca = 1.0
    m = len(ids)
    for ii in range(1, m):
        i = ids[ii]
        px, py, pz = xs[i], ys[i], zs[i]
        if ax * px + ay * py + az * pz >= ca - _EPS:
            continue
        ax, ay, az = px, py, pz
        ca = 1.0
        for jj in range(ii):
            j = ids[jj]
            qx, qy, qz = xs[j], ys[j], zs[j]
            if ax * qx + ay * qy + az * qz >= ca - _EPS:
                continue
            ax, ay, az, ca = _cone2(px, py, pz, qx, qy, qz)
            for tt in range(jj):
                t = ids[tt]
                rx, ry, rz = xs[t], ys[t], zs[t]
                if ax * rx + ay * ry + az * rz >= ca - _EPS:
                    continue
                ax, ay, az, ca = _cone3(
                    px, py, pz, qx, qy, qz, rx, ry, rz
                )
    return ax, ay, az, ca


def _brute_cone(xs, ys, zs):
    """解析穷举精确最小锥，返回 (ax, ay, az, cos_alpha)。

    最小包围锥的最优轴必为：某条单位法线本身、某两条法线的角平分
    方向、或某三条法线所定平面的法向（含反向）。逐一取候选并选使
    最小点积最大（锥最紧）者。O(k^3)，仅在跨越半球的少数情形调用。
    """
    k = len(xs)
    best_c = -2.0
    bx = by = bz = 0.0

    def consider(ax, ay, az):
        nonlocal best_c, bx, by, bz
        c = 1.0
        for t in range(k):
            d = ax * xs[t] + ay * ys[t] + az * zs[t]
            if d < c:
                c = d
        if c > best_c:
            best_c, bx, by, bz = c, ax, ay, az

    for i in range(k):
        px, py, pz = xs[i], ys[i], zs[i]
        consider(px, py, pz)
        # 对跖等退化下垂直轴也是候选
        vx, vy, vz = _perpendicular(px, py, pz)
        consider(vx, vy, vz)

    for i in range(k):
        px, py, pz = xs[i], ys[i], zs[i]
        for j in range(i + 1, k):
            ax, ay, az, _ = _cone2(
                px, py, pz, xs[j], ys[j], zs[j]
            )
            consider(ax, ay, az)

    for i in range(k):
        px, py, pz = xs[i], ys[i], zs[i]
        for j in range(i + 1, k):
            qx, qy, qz = xs[j], ys[j], zs[j]
            ux, uy, uz = qx - px, qy - py, qz - pz
            for t in range(j + 1, k):
                rx, ry, rz = xs[t], ys[t], zs[t]
                vx, vy, vz = rx - px, ry - py, rz - pz
                mx = uy * vz - uz * vy
                my = uz * vx - ux * vz
                mz = ux * vy - uy * vx
                ml = _sqrt(mx * mx + my * my + mz * mz)
                if ml < _EPS:
                    continue  # 共线退化：候选已由点/两点情形覆盖
                nx, ny, nz = mx / ml, my / ml, mz / ml
                # 两个法向方向都要作为候选：三点局部较优者未必是
                # 度量全部点时的全局最优轴
                consider(nx, ny, nz)
                consider(-nx, -ny, -nz)

    if best_c > 1.0:
        best_c = 1.0
    elif best_c < -1.0:
        best_c = -1.0
    return bx, by, bz, best_c


def _normalized(normals):
    """校验法线序列并单位化。

    返回 ``(xs, ys, zs, mx, my, mz)``：单位化分量三个列表，以及单位化
    法线之和（mean axis 的未归一化方向）。
    """
    xs, ys, zs = [], [], []
    mx = my = mz = 0.0
    for n in normals:
        x, y, z = _read_vec(n)
        ln = _sqrt(x * x + y * y + z * z)
        if ln == 0.0:
            raise ZeroNormalError("存在零长度法线，无法构造法线锥")
        ux, uy, uz = x / ln, y / ln, z / ln
        xs.append(ux)
        ys.append(uy)
        zs.append(uz)
        mx += ux
        my += uy
        mz += uz
    if not xs:
        raise EmptyMeshletError("法线列表为空，无法构造法线锥")
    return xs, ys, zs, mx, my, mz


def _min_cone(xs, ys, zs, mx, my, mz):
    """单位法线点集的精确最小包围锥，返回 (ax, ay, az, cos_alpha)。"""
    k = len(xs)
    if k == 1:
        return xs[0], ys[0], zs[0], 1.0

    ml = _sqrt(mx * mx + my * my + mz * mz)
    if ml < _EPS:
        # 和为零：必然跨越半球，直接精确穷举
        return _brute_cone(xs, ys, zs)
    mx /= ml
    my /= ml
    mz /= ml

    def try_lp(ids):
        """子集上求 LP 锥，仅当它是窄锥且包围全部点时才可信。

        窄锥（cos(alpha) >= 0，即 alpha <= pi/2）时点集含于某个闭半球，
        增量 LP 的基交换性质成立，结果即精确最小锥；跨越半球（宽锥）时
        LP 可能给出"包围但非最小"的结果，因此一律返回 None 触发穷举。
        """
        ax, ay, az, ca = _lp_cone(xs, ys, zs, ids)
        if ca < 0.0:
            return None
        for t in range(k):
            if ax * xs[t] + ay * ys[t] + az * zs[t] < ca - _EPS:
                return None
        return ax, ay, az, ca

    # 取到 mean axis 点积最小（最极端）的 _SUBSET 个点；常见情形下
    # 精确最小锥的边界点都在其中。
    ids = nsmallest(
        _SUBSET, range(k),
        key=lambda i: mx * xs[i] + my * ys[i] + mz * zs[i],
    )
    found = try_lp(ids)
    if found is not None:
        return found

    # 子集不足或为宽锥：按极端度全排序后倍增重试
    order = sorted(
        range(k),
        key=lambda i: mx * xs[i] + my * ys[i] + mz * zs[i],
    )
    q = _SUBSET * 2
    while q < k:
        found = try_lp(order[:q])
        if found is not None:
            return found
        q *= 2

    # 全集 LP 若仍为宽锥或不包围，则解析穷举给出精确结果
    found = try_lp(order)
    if found is not None:
        return found
    return _brute_cone(xs, ys, zs)


def _bounds_of(verts):
    """校验顶点并求 (cx, cy, cz, radius)，球心为质心。"""
    k = 0
    sx = sy = sz = 0.0
    pts = []
    for v in verts:
        x, y, z = _read_vec(v)
        pts.append((x, y, z))
        sx += x
        sy += y
        sz += z
        k += 1
    if k == 0:
        raise EmptyMeshletError("顶点列表为空，无法构造包围球")

    cx, cy, cz = sx / k, sy / k, sz / k
    r2 = 0.0
    for x, y, z in pts:
        dx = x - cx
        dy = y - cy
        dz = z - cz
        d2 = dx * dx + dy * dy + dz * dz
        if d2 > r2:
            r2 = d2
    return cx, cy, cz, _sqrt(r2)


class MeshletCull:
    """网格片球锥包围与背面锥剔除。"""

    def cone(self, normals):
        """法线锥。

        参数为三维向量序列，每个向量长度必须非零且分量有限。
        返回 ``((ax, ay, az), alpha)``：单位锥轴与锥半角（弧度）。
        空序列或非法向量抛出 :class:`MeshletError` 子类。
        """
        xs, ys, zs, mx, my, mz = _normalized(normals)
        ax, ay, az, ca = _min_cone(xs, ys, zs, mx, my, mz)
        return (ax, ay, az), _acos(ca)

    def bounds(self, verts):
        """包围球。

        球心为顶点质心，半径为顶点到质心的最大距离。
        返回 ``(cx, cy, cz, radius)``；空序列或非法顶点抛出
        :class:`MeshletError` 子类。
        """
        return _bounds_of(verts)

    def cull(self, verts, normals, view):
        """背面锥剔除判定。

        参数
        ----
        verts : 三维顶点序列
        normals : 与顶点等长的三维（非零）法线序列
        view : 视点（相机位置）三维向量

        返回
        -------
        bool：``True`` 表示整个网格片相对视点完全背向、可剔除；
        ``False`` 表示可见或无法保守判定。判定保持保守，绝不会剔除
        实际可见的片。
        """
        try:
            nv = len(verts)
            nn = len(normals)
        except TypeError:
            raise MeshletError("verts 与 normals 必须是序列")
        if nv == 0 or nn == 0:
            raise EmptyMeshletError("网格片顶点/法线列表为空")
        if nv != nn:
            raise MeshletError(
                "顶点数(%d)与法线数(%d)不一致" % (nv, nn)
            )

        ex, ey, ez = _read_vec(view, exc=InvalidViewError)
        xs, ys, zs, mx, my, mz = _normalized(normals)
        ax, ay, az, ca = _min_cone(xs, ys, zs, mx, my, mz)
        alpha = _acos(ca)
        cx, cy, cz, radius = _bounds_of(verts)

        # 球心指向视点的向量
        dx, dy, dz = ex - cx, ey - cy, ez - cz
        dist = _sqrt(dx * dx + dy * dy + dz * dz)

        # 视点位于球内（含球心）：可能看到正面，保守不剔除
        if dist <= radius:
            return False

        # 视线方向相对球心方向的最大张角 beta = asin(r / dist)
        sb = radius / dist
        if sb > 1.0:
            sb = 1.0
        beta = _asin(sb)

        # angle(axis, d) >= pi/2 + alpha + beta 等价于
        # dot(axis, d_unit) <= -sin(alpha + beta)
        threshold = -_sin(alpha + beta)
        dot_unit = (ax * dx + ay * dy + az * dz) / dist
        return dot_unit <= threshold
