"""
装饰器顺序与依赖注入演示
运行方式: python decorator_demo.py
"""
import time
import functools
from typing import Annotated, get_type_hints


# =====================================================================
# 1. 基础设施：模拟数据库与连接池
# =====================================================================
class Connection:
    _counter = 0

    def __init__(self):
        Connection._counter += 1
        self.id = Connection._counter
        print(f"      🔌 建立连接 #{self.id}")

    def begin(self):
        print(f"      ▶️  连接#{self.id} 开启事务")

    def commit(self):
        print(f"      ✅ 连接#{self.id} 提交事务")

    def rollback(self):
        print(f"      ⛔ 连接#{self.id} 回滚事务")

    def close(self):
        print(f"      🔌 关闭连接 #{self.id}")

    def execute(self, sql):
        print(f"      💾 连接#{self.id} 执行: {sql}")


def get_connection():
    """模拟连接池：每次调用返回一个新的连接"""
    return Connection()


# 模拟一个全局配置（单例，整个应用生命周期只有一个）
GLOBAL_CONFIG = {"app_name": "OrderSystem", "timeout": 30}


# =====================================================================
# 2. 核心装饰器
# =====================================================================
class Inject:
    """依赖注入的标记类"""
    pass


class Factory:
    """工厂标记：告诉 inject 装饰器，每次调用时执行该函数获取新实例"""
    def __init__(self, fn):
        self.fn = fn


def inject(**injects):
    """通用依赖注入装饰器（支持单例和 Factory）"""
    def decorator(func):
        hints = get_type_hints(func, include_extras=True)
        # 找出所有带有 Inject() 标记的参数
        injected_names = [
            name for name, hint in hints.items()
            if hasattr(hint, "__metadata__")
            and any(isinstance(m, Inject) for m in hint.__metadata__)
        ]

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            print(f"    [inject] 补全依赖参数...")
            for name in injected_names:
                if name not in kwargs:
                    value = injects[name]
                    # 如果是 Factory，每次调用获取新实例；否则直接传入（单例）
                    kwargs[name] = value.fn() if isinstance(value, Factory) else value
            return func(*args, **kwargs)
        return wrapper
    return decorator


def transaction(func):
    """事务管理装饰器：自动处理连接获取、事务开启/提交/回滚/关闭"""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        print(f"    [transaction] 准备事务...")
        conn = get_connection()
        conn.begin()
        try:
            # 将连接作为 conn 参数注入给业务函数
            result = func(*args, conn=conn, **kwargs)
            conn.commit()
            return result
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    return wrapper


def retry(times=3, delay=0.01):
    """重试装饰器"""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for i in range(times):
                try:
                    print(f"  [retry] ── 第 {i+1}/{times} 次尝试 ──")
                    return func(*args, **kwargs)
                except Exception as e:
                    print(f"  [retry] ✗ 失败 ({type(e).__name__}: {e})")
                    if i == times - 1:
                        print(f"  [retry] 已达最大重试次数，向上抛出异常\n")
                        raise
                    time.sleep(delay)
        return wrapper
    return decorator


# =====================================================================
# 3. 场景演示
# =====================================================================

def run_scenario_1_wrong():
    """❌ 错误场景：@transaction 在外，@retry 在内"""
    print("\n" + "=" * 60)
    print("场景 1：❌ 错误写法（@transaction 在外，@retry 在内）")
    print("嵌套结构: transaction -> retry -> business")
    print("后果: 三次重试共用同一个连接和事务，数据库状态会脏")
    print("=" * 60)

    @transaction
    @retry(times=2)
    def create_order(order_id: int, conn: Connection):
        print(f"      >>> 业务逻辑: 处理订单 {order_id}")
        conn.execute(f"INSERT INTO orders VALUES ({order_id})")
        raise RuntimeError("模拟网络超时")

    try:
        create_order(999)
    except RuntimeError:
        print("🔴 最终结果：订单创建失败")


def run_scenario_2_right():
    """✅ 正确场景：@retry 在外，@transaction 在内"""
    print("\n" + "=" * 60)
    print("场景 2：✅ 正确写法（@retry 在外，@transaction 在内）")
    print("嵌套结构: retry -> transaction -> business")
    print("后果: 每次重试都会获取全新的连接和干净的事务")
    print("=" * 60)

    @retry(times=2)
    @transaction
    def create_order(order_id: int, conn: Connection):
        print(f"      >>> 业务逻辑: 处理订单 {order_id}")
        conn.execute(f"INSERT INTO orders VALUES ({order_id})")
        raise RuntimeError("模拟网络超时")

    try:
        create_order(999)
    except RuntimeError:
        print("🔴 最终结果：订单创建失败")


def run_scenario_3_advanced_inject():
    """🌟 进阶场景：使用带 Factory 的 @inject 替代 @transaction"""
    print("\n" + "=" * 60)
    print("场景 3：🌟 进阶写法（用 inject + Factory 实现事务管理）")
    print("嵌套结构: retry -> inject(Factory) -> business")
    print("优势: 统一使用 inject 装饰器，单例和每次新建的资源都能处理")
    print("=" * 60)

    # 注意：config 是单例字典，conn 是 Factory 每次新建
    @retry(times=2)
    @inject(config=GLOBAL_CONFIG, conn=Factory(get_connection))
    def create_order(order_id: int, 
                     config: Annotated[dict, Inject()], 
                     conn: Annotated[Connection, Inject()]):
        print(f"      >>> 业务逻辑: 处理订单 {order_id} (来自 {config['app_name']})")
        conn.begin()
        try:
            conn.execute(f"INSERT INTO orders VALUES ({order_id})")
            raise RuntimeError("模拟网络超时")
        finally:
            conn.rollback()
            conn.close()

    try:
        create_order(999)
    except RuntimeError:
        print("🔴 最终结果：订单创建失败")


# =====================================================================
# 4. 主程序入口
# =====================================================================
if __name__ == "__main__":
    print("🚀 开始执行装饰器顺序演示...\n")
    
    run_scenario_1_wrong()
    run_scenario_2_right()
    run_scenario_3_advanced_inject()
    
    print("\n" + "=" * 60)
    print("✨ 演示结束。请观察终端输出中的连接 ID (#1, #2...) 和事务状态！")
    print("=" * 60)