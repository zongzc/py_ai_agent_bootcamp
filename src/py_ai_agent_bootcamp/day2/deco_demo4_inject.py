"""
装饰器注入 + 签名隐藏 完整演示
运行：uv run python src/py_ai_agent_bootcamp/day2/deco_demo4_inject.py
"""

import inspect
from functools import wraps
from typing import Annotated, get_type_hints


# ========== 1. 定义注入标记用的类型 ==========

class Context:
    """模拟请求上下文，实际项目中通常是用户信息、租户信息、trace_id 等"""
    def __init__(self, user_id: str, session: str):
        self.user_id = user_id
        self.session = session


class DB:
    """模拟数据库连接"""
    def query(self, sql: str):
        return f"<执行SQL: {sql}>"


# ========== 2. 通用注入装饰器 ==========

def inject(**injects):
    """
    装饰器工厂：把指定的依赖注入到被 Annotated 标记的参数上，
    并从对外暴露的签名中隐藏这些参数。

    用法：
        @inject(db=DB(), context=Context(...))
        def func(order_id: str, context: Annotated[Context, "injected"] = None):
            ...
    """
    def decorator(func):
        # --- 第一步：找出哪些参数被标记为"需要注入" ---
        hints = get_type_hints(func, include_extras=True)
        injected_names = [
            name for name, hint in hints.items()
            if hasattr(hint, "__metadata__")   # Annotated 类型才有 __metadata__
        ]

        # --- 第二步：启动时校验，防止漏传或多传 ---
        missing = set(injected_names) - set(injects)
        if missing:
            raise TypeError(f"以下参数被标记为注入但未提供值：{sorted(missing)}")
        extra = set(injects) - set(injected_names)
        if extra:
            raise TypeError(f"提供了注入值但参数未被标记为注入：{sorted(extra)}")

        # --- 第三步：真正的包装函数 ---
        @wraps(func)
        def wrapper(*args, **kwargs):
            # bind_partial：允许暂时缺少某些参数（因为后面会补上）
            bound = inspect.signature(func).bind_partial(*args, **kwargs)
            bound.apply_defaults()
            # 把注入的依赖塞进参数字典
            bound.arguments.update(injects)
            # 用补全后的参数调用原函数
            return func(*bound.args, **bound.kwargs)

        # --- 第四步：重写对外签名，隐藏被注入的参数 ---
        original_sig = inspect.signature(func)
        visible_params = [
            p for name, p in original_sig.parameters.items()
            if name not in injected_names
        ]
        wrapper.__signature__ = original_sig.replace(parameters=visible_params)

        return wrapper
    return decorator


# ========== 3. 业务函数 ==========

@inject(
    context=Context(user_id="u_10086", session="s_abc"),
    db=DB(),
)
def search_order(
    order_id: str,
    keyword: str = "",
    context: Annotated[Context, "injected"] = None,
    db: Annotated[DB, "injected"] = None,
):
    """搜索订单"""
    print(f"[context] user={context.user_id} session={context.session}")
    print(f"[db]      {db.query('SELECT * FROM orders')}")
    print(f"[业务]    搜索订单 order_id={order_id} keyword={keyword!r}")
    return {"order_id": order_id, "status": "paid"}


# ========== 4. 演示 ==========

if __name__ == "__main__":
    print("=" * 60)
    print("【1】调用函数（不用传 context 和 db）")
    print("=" * 60)
    result = search_order(order_id="A001", keyword="手机")
    print(f"返回值: {result}")

    print()
    print("=" * 60)
    print("【2】对外暴露的签名（context/db 已隐藏）")
    print("=" * 60)
    print(f"完整签名 : {inspect.signature(search_order)}")
    print(f"参数列表 : {list(inspect.signature(search_order).parameters)}")

    print()
    print("=" * 60)
    print("【3】原函数签名（内部仍是完整的）")
    print("=" * 60)
    print(f"原始签名 : {inspect.signature(search_order.__wrapped__)}")

    print()
    print("=" * 60)
    print("【4】撞名测试：业务函数自己的 context 不受影响")
    print("=" * 60)

    @inject(context=Context(user_id="u_999", session="s_xyz"))
    def summarize(text: str, context: Annotated[Context, "injected"] = None):
        """这里的 context 是被注入的"""
        return f"[{context.user_id}] 摘要: {text}"

    print(summarize(text="今天天气很好"))

    # 如果业务函数有个叫 context 的参数但【没有】Annotated 标记，
    # 装饰器完全不会碰它
    @inject(db=DB())
    def another_func(context: str, db: Annotated[DB, "injected"] = None):
        """这里的 context 是业务参数，不会被注入"""
        return f"业务context={context}, db={db}"

    print(another_func(context="我是业务自己的上下文"))