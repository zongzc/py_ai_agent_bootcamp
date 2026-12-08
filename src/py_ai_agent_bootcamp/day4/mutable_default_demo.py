"""Day4 插播实验：可变默认值到底坑在哪（Pydantic 安全 / dataclass 直接拒绝 / 函数参数才是真雷）

运行：
  uv run python -m py_ai_agent_bootcamp.day4.mutable_default_demo
  pip 对照：python -m py_ai_agent_bootcamp.day4.mutable_default_demo
（放到 src/py_ai_agent_bootcamp/day4/ 下，确认 day4/__init__.py 存在）
"""
from dataclasses import dataclass, field
from pydantic import BaseModel, Field


# ───────────── 真雷区：函数默认参数只在「定义那一刻」求值一次 ─────────────
def add_bad(x, acc=[]):
    """❌ 反面教材：acc 这个 list 全局只有一份"""
    acc.append(x)
    return acc


def add_good(x, acc=None):
    """✅ 正确姿势：默认 None，函数内部再新建"""
    if acc is None:
        acc = []
    acc.append(x)
    return acc

def add_int(x, acc=0):      # acc 默认值 0，同样只造一次
    acc = acc + x           # ★ 这不是"改 0"，是"算个新数，让 acc 指向它"
    return acc

# ───────────── 原生 dataclass：Python 帮你拦住了 ─────────────
@dataclass
class SafeDataclass:
    tags: list = field(default_factory=list)   # dataclass 里唯一正确的写法


# ───────────── Pydantic：写 = [] 是安全的 ─────────────
class PydBox(BaseModel):
    tags: list[str] = ["a", "b"]   # 默认值里塞了内容，也不会被实例改动污染


class Leaf(BaseModel):
    n: int


class PydTree(BaseModel):
    leaves: list[Leaf] = []        # ← 你点② 的 daily: list[DailyWeather] = [] 就是这个形态


def main() -> None:
    print("--- ① 函数默认参数：list 被共享（这是真 bug） ---")
    print("  add_bad(1) ->", add_bad(1))
    print(add_bad.__defaults__)
    print("  add_bad(2) ->", add_bad(2), "  # 期望 [2]，实际被上一次的 1 污染")
    print(add_bad.__defaults__)
    print("  两次 acc 是同一个对象吗 ->", add_bad.__defaults__[0] is add_bad.__defaults__[0])
    print("  add_bad(3, acc=[4,5,6]) ->", add_bad(3, acc=[4,5,6]))
    print("  add_bad(7) ->", add_bad(7))
    print("  add_good(1) ->", add_good(1))
    print("  add_good(2) ->", add_good(2), "  # 每次新建，干净")

    print("\n--- ② 普通类 __init__ 的可变默认：同样共享 ---")
    class A:
        def __init__(self, items=[]):
            self.items = items
    a1, a2 = A(), A()
    a1.items.append("x")
    print("  a1.items =", a1.items, "| a2.items =", a2.items, "  # a2 凭空多了 x")

    print("\n--- ③ 原生 dataclass 里写 tags: list = []：直接不让定义 ---")
    try:
        @dataclass
        class Bad:
            tags: list = []
        print("  居然定义成功了（不该发生）")
    except ValueError as e:
        print("  ValueError:", e)
    d1, d2 = SafeDataclass(), SafeDataclass()
    d1.tags.append("x")
    print("  用 default_factory: d1.tags =", d1.tags, "| d2.tags =", d2.tags, "  # 隔离")

    print("\n--- ④ Pydantic：= [...] 也安全，每个实例各得一份拷贝 ---")
    b1, b2 = PydBox(), PydBox()
    b1.tags.append("c")
    print("  b1.tags =", b1.tags)
    print("  b2.tags =", b2.tags, "  # 没有跟着变 -> 真隔离")
    print("  类上记录的默认值(未被污染):", PydBox.model_fields["tags"].default)
    t1, t2 = PydTree(), PydTree()
    t1.leaves.append(Leaf(n=1))
    print("  t1.leaves =", t1.leaves, "| t2.leaves =", t2.leaves)
    print("  显式等价写法 Field(default_factory=list) ->",
          PydBox.model_fields["tags"].default)

    print("\n=== 一句话结论 ===")
    print("共享 bug 的真身是「函数默认参数只求值一次」；")
    print("dataclass 主动报错拦住你（逼你用 default_factory）；")
    print("Pydantic 内部已按实例拷贝默认值，写 = [] 安全，但写成 Field(default_factory=list) 更能表达意图。")

    print(add_int(1))
    print(add_bad(2))

if __name__ == "__main__":
    main()
