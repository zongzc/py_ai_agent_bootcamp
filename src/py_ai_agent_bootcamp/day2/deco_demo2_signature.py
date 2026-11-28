import inspect
from functools import wraps

def inject_context(context):
    """装饰器：向被装饰函数注入 context，但对外的签名不暴露它"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # 用 bind_partial：允许暂时缺少 context
            bound = inspect.signature(func).bind_partial(*args, **kwargs)
            bound.apply_defaults()
            bound.arguments['context'] = context
            return func(*bound.args, **bound.kwargs)
        return wrapper
    return decorator


@inject_context(context={"user_id": "u_10086", "session": "s_abc"})
def search_order(context, order_id, keyword=""):
    """搜索订单"""
    print(f"  [context] user={context['user_id']} session={context['session']}")
    print(f"  [业务] 搜索订单 order_id={order_id} keyword={keyword!r}")
    return {"order_id": order_id, "status": "paid"}


print(search_order(order_id="A001", keyword="手机"))

sig = inspect.signature(search_order)
print(f"\n完整签名：{sig}")
print(f"暴露给 LLM 的参数：{[n for n in sig.parameters if n != 'context']}")