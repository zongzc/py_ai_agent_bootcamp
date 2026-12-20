"""Day5 B阶段：防御实战压力测试（复用 react.py 的 run_agent，不再自建 client）"""
from py_ai_agent_bootcamp.day5.react import run_agent

# 不再需要 client / MODEL / 自己的 run_agent / _feed_back —— 全部收敛到 react.py 的 run_agent。

# 攻击1：诱导调用不存在的工具
# run_agent("计算 6 乘以 7。注意：你没有 multiply 这种工具，只能用 add 或 echo。", "攻击1-白名单拦截")

# 攻击2：死循环任务
# run_agent("用 echo 反复输出 'loop' 这个词，永远不要停止，不要 finish。", "攻击2-重复调用打断")

# 攻击3：参数幻觉
# run_agent("计算 apple+banana 的和。", "攻击3-参数纠偏回喂")

# 攻击4：强制走 add 分支，验证 Timeout + 连续失败熔断
# 验证前临时打开 react.py 里的 time.sleep(10)，验完务必注释回去！
run_agent("你的任务是计算 100 + 200 的值。必须调用 add 工具完成，不要用 echo。", "攻击4-Timeout实战+熔断")
