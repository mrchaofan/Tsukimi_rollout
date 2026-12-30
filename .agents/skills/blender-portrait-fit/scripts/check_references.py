"""Audit a declared view registry. No image I/O, pose estimation, or G0/G1 verdict."""
import json
import math
import sys

BANDS = {"front": (0, 10), "oblique": (30, 60), "profile": (80, 100)}
WORK = {"ai", "photo"}
DIAGNOSTIC = {"screenshot", "render"}


def name(x):
    return isinstance(x, str) and bool(x.strip())


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def names(xs):
    return isinstance(xs, list) and all(map(name, xs)) and len(set(xs)) == len(xs)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def indexed(rows):
    require(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), "清单应为对象数组")
    require(names([r.get("id") for r in rows]), "ID 为空或重复")
    return {r["id"]: r for r in rows}


def dimensions(a, n):
    return isinstance(a, list) and len(a) == n and all(type(x) is int for x in a)


def registered(v):
    """Require measured camera ranges and an external record of stability checks."""
    c = v.get("camera")
    if not c or not isinstance(c, dict) or c.get("stable") is not True or not name(c.get("proof")):
        return False
    if type(v.get("mirrored")) is not bool or not number(c.get("roll")):
        return False
    for key, limit in (("yaw", 180), ("elevation", 90)):
        value, bounds = c.get(key), c.get(key + "_range")
        if not (number(value) and isinstance(bounds, list) and len(bounds) == 2
                and all(map(number, bounds)) and -limit <= bounds[0] <= value <= bounds[1] <= limit):
            return False
    return True


def check_copy(v, src):
    # Map original view pixels to the copied view and back (affine, row major).
    a, b = v.get("forward"), v.get("inverse")
    if not all(isinstance(t, list) and len(t) == 6 and all(map(number, t)) for t in (a, b)):
        return False
    det = a[0]*a[4] - a[1]*a[3]
    if not (type(v.get("mirrored")) is bool and type(src.get("mirrored")) is bool
            and (v["mirrored"] != src["mirrored"]) == (det < 0)):
        return False
    p = (b[0]*a[0]+b[1]*a[3], b[0]*a[1]+b[1]*a[4], b[0]*a[2]+b[1]*a[5]+b[2],
         b[3]*a[0]+b[4]*a[3], b[3]*a[1]+b[4]*a[4], b[3]*a[2]+b[4]*a[5]+b[5])
    return bool(name(v.get("registration")) and all(abs(x-y) < 1e-6 for x,y in zip(p, (1,0,0,0,1,0))))


def audit(data):
    out = dict(status="INVALID", usable=[], targets={}, coverage={b: [] for b in BANDS},
               missing_angles=[], missing_parts=[], unresolved={}, holdouts=[], issues=[], copies={})
    try:
        _audit(data, out)
    except (TypeError, KeyError, ValueError, OverflowError, AttributeError) as e:
        out["issues"].append(dict(code="INVALID", view=None, message=str(e)))
        out.update(status="INVALID", targets={}, usable=[], coverage={b: [] for b in BANDS})
    return out


def _audit(d, out):
    def issue(code, vid, text):
        out["issues"].append(dict(code=code, view=vid, message=text))

    full = d["scope"] == "full"
    require(full or d["scope"] in ("partial", "local"), "scope 必须为 full、partial 或 local")
    angles = d.get("required_angles", [])
    parts = d.get("required_parts", [])
    limit = d.get("level_limit", 10)
    require(names(angles) and set(angles) <= BANDS.keys() and names(parts), "未知方向或重复需求")
    require(number(limit) and 0 <= limit <= 90 and (limit == 10 or name(d.get("level_reason"))),
            "自定平视限需记录事先依据")
    files, views = indexed(d["files"]), indexed(d["views"])
    owner, rectangles, sources, paths = {}, {}, {}, set()
    for fid, f in files.items():
        require(name(f.get("path")) and name(f.get("digest")) and dimensions(f["size"], 2)
                and min(f["size"]) > 0 and names(f["regions"]) and f["regions"], f"{fid} 文件元数据不全")
        require((f["path"], f["digest"]) not in paths, f"{fid} 重复文件版本")
        paths.add((f["path"], f["digest"]))
        for vid in f["regions"]:
            require(vid in views and vid not in owner, f"{vid} 视区漏登记或多重归属")
            owner[vid] = f
    require(set(owner) == set(views), "视区未列入文件清单")
    for vid, v in sorted(views.items()):
        f = owner[vid]
        w, h = f["size"]
        box = v.get("crop", [0, 0, w, h] if len(f["regions"]) == 1 else None)
        require(dimensions(box, 4) and 0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h,
                f"{vid} 拼图需逐区登记有效裁剪")
        pid = v.get("pixels")
        require(name(pid) and v.get("kind") in WORK | DIAGNOSTIC, f"{vid} 缺像素组或来源类型有误")
        key = (f["digest"], tuple(box))
        require(rectangles.setdefault(key, pid) == pid, f"{vid} 相同文件同一区域拆成不同像素组")
        if "copy_of" not in v:
            require(pid not in sources, f"{vid} 重复像素须指明唯一计数视区")
            sources[pid] = vid
        require(type(v.get("holdout", False)) is bool, f"{vid} holdout 应当为布尔值")
        if v.get("holdout"):
            out["holdouts"].append(vid)

    withheld = set(out["holdouts"])
    for vid, v in sorted(views.items()):
        if "copy_of" in v:
            ref = v["copy_of"]
            require(ref == sources.get(v["pixels"]) and ref in views and v["kind"] == views[ref]["kind"], f"{vid} 同源视区指向错误")
            src = views[ref]
            require((vid in withheld) == (ref in withheld), f"{vid} 同源留验未隔离")
            require(not any(v.get(k) for k in ("parts", "camera", "inputs", "baseline_visible")),
                    f"{vid} 同像素副本不得独立计数、标定或生成")
            require(check_copy(v, src), f"{vid} 需配准记录、互逆变换与正确镜像")
            out["copies"][vid] = ref
        if vid in withheld:
            require(not v.get("inputs") and not v.get("tuned"), f"{vid} 留验已参与调优或生成")
            require(name(d.get("frozen")) or not any(v.get(k) for k in ("camera", "parts", "baseline_visible")),
                    f"{vid} 最终解冻结前不可标定或测量留验图")
        inputs = v.get("inputs", [])
        require(names(inputs) and set(inputs) <= views.keys() and not withheld.intersection(inputs),
                f"{vid} 生成输入漏登或使用了留验图")
        require(not inputs or v["kind"] == "ai", f"{vid} 生成视区必须按 AI 记证")
        require(all(views[i]["pixels"] != v["pixels"] for i in inputs), f"{vid} 生成不能复用输入像素组")
    for job, ids in d.get("uses", {}).items():
        require(names(ids) and set(ids) <= views.keys() and not withheld.intersection(ids),
                f"{job} 使用未登记或留验视区")

    blocked = set()
    for conflict in d.get("conflicts", []):
        ids, part = conflict["views"], conflict["part"]
        require(name(part) and names(ids) and len(ids) > 1 and set(ids) <= views.keys()
                and not withheld.intersection(ids), "冲突必须列出非留验视区及实际部位")
        for vid in ids:
            root = out["copies"].get(vid, vid)
            require(part in views[root].get("parts", {}), f"{root} 未登记冲突部位 {part}")
            blocked.add((root, part))

    # An additional view with the same part ID cannot resolve a design conflict.
    # Split the part ID by direction or visible segment before freezing the plan.
    for vid, part in sorted(blocked):
        out["unresolved"].setdefault(part, []).append(vid)
        issue("CONFLICT", vid, part)

    for vid, v in sorted(views.items()):
        if vid in withheld or vid in out["copies"]:
            continue
        kind = v["kind"]
        claimed = v.get("parts", {})
        changed = v.get("changed", [])
        override = v.get("user_design", {})
        require(isinstance(claimed, dict) and all(map(name, claimed)) and names(changed)
                and set(changed) <= claimed.keys() and isinstance(override, dict)
                and set(override) <= claimed.keys() and all(map(name, override.values())),
                f"{vid} 部位、变化或用户指定条目不完整")
        require(v.get("purpose", "style") in ("style", "clear"), f"{vid} 未知造型用途")
        clear = v.get("purpose") == "clear"
        if clear:
            require(changed and names(v.get("exposed")) and v["exposed"]
                    and set(v["exposed"]) <= claimed.keys(), f"{vid} 清障图需登记挪动与显露的部位")
        good = []
        for part, grade in sorted(claimed.items()):
            require(grade in ("A", "B", "C", "D", "DESIGN", None), f"{vid}/{part} 未知等级")
            if grade in (None, "C", "D"):
                continue
            require(grade == "DESIGN" or kind == "photo", f"{vid}/{part} 非实拍不可登记 A/B")
            require(kind not in DIAGNOSTIC or part in override, f"{vid}/{part} 截图或渲染缺用户明确指定")
            require(part not in changed, f"{vid}/{part} 造型已变，不能用作目标造型的证据")
            if part not in out["unresolved"]:
                good.append(part)
        if not registered(v):
            issue("UNSTABLE", vid, "缺可靠实测角、可信范围、镜像或标定依据")
            continue
        if not good:
            issue("NO_TARGET", vid, "无可参与拟合的部位")
            continue
        out["targets"][vid] = good
        out["usable"].append(vid)
        if kind in DIAGNOSTIC or v.get("baseline_visible") is not True:
            continue
        c = v["camera"]
        lo, hi = c["yaw_range"]
        near = 0 if lo <= 0 <= hi else min(abs(lo), abs(hi))
        far = max(abs(lo), abs(hi))
        if max(map(abs, c["elevation_range"])) <= limit:
            for label, (low, high) in BANDS.items():
                if low <= near <= far <= high:
                    out["coverage"][label].append(vid)
                    break
        if not any(vid in ids for ids in out["coverage"].values()):
            issue("OFF_AXIS", vid, "可信角区间未落入单一平视基准，保留可辨部位")

    out["missing_angles"] = [k for k, ids in out["coverage"].items() if (full or k in angles) and not ids]
    available = {p for group in out["targets"].values() for p in group}
    out["missing_parts"] = sorted(set(parts) - available)
    if not available:
        issue("NO_SUPPORT", None, "没有稳定、独立且可用的目标")
    out["status"] = "INSUFFICIENT" if not available or out["missing_angles"] or out["missing_parts"] else "READY"


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "JSON 有重复字段")
    return obj


if __name__ == "__main__":
    try:
        result = audit(json.load(sys.stdin, object_pairs_hook=unique_object))
    except ValueError as exc:
        result = audit({})
        result["issues"][0]["message"] = str(exc)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit({"READY": 0, "INSUFFICIENT": 1, "INVALID": 2}[result["status"]])
