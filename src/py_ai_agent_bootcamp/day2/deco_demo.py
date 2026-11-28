def log_time(func):
    # print("我被装饰了, func 是：", func)
    # return func
    def wrapper(*args, **kwargs):
        print("===函数开始执行===")
        # func(*args, **keyword)
        result = func(*args, **kwargs)
        print("===函数执行结束===")
        return result
    return wrapper

@log_time
# def hello(name):
#     print(f"hello {name} 执行了")
def hello(name, age=18):
    print(f"hello {name} 执行了, age={age}")
    return "done"
def add(a, b):
    return a + b


print(hello)
print(hello.__name__)
r = hello("张三", age=20)
print("hello 返回：", r)
result = add(3, 5)
print("拿到的是：", result)
