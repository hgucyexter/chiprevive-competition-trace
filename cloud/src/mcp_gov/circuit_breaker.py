"""熔断器（确定性状态机，时钟可注入）。

状态迁移 closed -> open -> half_open -> closed：
  - closed：连续失败达阈值 -> open；
  - open：拒绝调用，经过 recovery_timeout 后放行一次试探 -> half_open；
  - half_open：试探成功 -> closed，失败 -> open。
clock 可注入（默认 time.monotonic），离线测试用假时钟即可确定性复现，
无需真实 sleep。
"""
import math
import time
from typing import Callable, List


class BreakerOpenError(RuntimeError):
    pass


CLOSED, OPEN, HALF_OPEN = 'closed', 'open', 'half_open'


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5,
                 recovery_timeout: float = 30.0,
                 clock: Callable[[], float] = time.monotonic):
        if failure_threshold < 1:
            raise ValueError("failure_threshold 必须 >= 1")
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._clock = clock
        self.state = CLOSED
        self._failures = 0
        self._opened_at = 0.0

    @classmethod
    def adaptive_from(cls, latencies: List[float], error_rate: float = 0.0,
                      n: int = None, default_recovery: float = 30.0,
                      default_threshold: int = 5,
                      clock: Callable[[], float] = time.monotonic):
        """D27：由最近 N 次延迟与错误率推导恢复时间与失败阈值；默认值不变。"""
        vals = sorted(float(x) for x in latencies if x is not None and float(x) > 0)
        if not vals:
            return cls(failure_threshold=default_threshold,
                       recovery_timeout=default_recovery, clock=clock)
        p95 = vals[min(len(vals) - 1, int(0.95 * len(vals)))]
        recovery = max(default_recovery, 4.0 * p95)
        count = n if n is not None else len(vals)
        threshold = max(3, math.ceil(max(0.0, error_rate) * count)) if count else default_threshold
        return cls(failure_threshold=threshold, recovery_timeout=recovery,
                   clock=clock)

    def allow(self) -> bool:
        """当前是否允许调用；open 且超时则转 half_open 并放行一次。"""
        if self.state == CLOSED:
            return True
        if self.state == OPEN:
            if self._clock() - self._opened_at >= self.recovery_timeout:
                self.state = HALF_OPEN
                return True
            return False
        return True  # half_open 允许试探

    def guard(self) -> None:
        """allow() 的断言版：不允许时抛 BreakerOpenError。"""
        if not self.allow():
            raise BreakerOpenError(
                f'熔断器打开：连续失败 {self._failures} 次，'
                f'需等待 {self.recovery_timeout:g}s 恢复')

    def record_success(self) -> None:
        self._failures = 0
        self.state = CLOSED

    def record_failure(self) -> None:
        if self.state == HALF_OPEN:
            self.state = OPEN
            self._opened_at = self._clock()
            return
        self._failures += 1
        if self._failures >= self.failure_threshold:
            self.state = OPEN
            self._opened_at = self._clock()
