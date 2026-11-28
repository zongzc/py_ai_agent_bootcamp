import functools
import inspect

def log_time(func):

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        print("===函数开始执行===")
        result = func(*args, **kwargs)
        print("===函数执行结束===")
        return result

    return wrapper


def log_time_no_wraps(func):
    """不带 wraps 的版本，用来做对比"""

    def wrapper(*args, **kwargs):
        print("===函数开始执行===")
        result = func(*args, **kwargs)
        print("===函数执行结束===")
        return result

    return wrapper


def hello(name, age=18):
    """向某人打招呼"""
    print(f"hello {name} 执行了, age={age}")
    return "done"


def show(tag, f):
    print(f"\n----- {tag} -----")
    print("函数对象  :", f)
    print("__name__  :", f.__name__)
    print("__doc__   :", f.__doc__)
    print("__dict__  :", f.__dict__)


# 同一个 hello，分别用两种装饰器包一遍
show("没加 wraps", log_time_no_wraps(hello))
show("加了 wraps", log_time(hello))

print(f"\n原始hello签名: {inspect.signature(hello)}")
print(f"没加wraps签名: {inspect.signature(log_time_no_wraps(hello))}")
print(f"加了wraps签名: {inspect.signature(log_time(hello))}")

def dynamic_call(func, **kwargs):
    """模拟框架按签名自动传参（FastAPI / pytest fixture 的做法）"""
    sig = inspect.signature(func)
    need = list(sig.parameters.keys())
    print(f"\n {func.__name__} 声明的参数：{need}")
    valid = {k: v for k, v in kwargs.items() if k in need}
    print(f"筛选后实际传入：{valid}")
    try:
        func(**valid)
    except TypeError as e:
        print(f"调用失败：{e}")

args = {"name": "张三", "age": 25}
dynamic_call(log_time_no_wraps(hello), **args)
dynamic_call(log_time(hello), **args)

def double_call(func):
    """调用两次，且尝试给原函数补参数"""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)
        print("第二次调用。。。")
        return func(*args, **kwargs)
    return wrapper

@double_call
def add(a, b):
    return a + b

print(f"\n签名: {inspect.signature(add)}")
print(f"返回值：{add(1, 2)}")
print(f"是否同一对象：{add.__wrapped__ is add}")

