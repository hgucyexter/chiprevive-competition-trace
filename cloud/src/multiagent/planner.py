"""DAG 规划器（确定性、零 LLM）。

把专家按 STAGE_ORDER 构建为有向无环图：阶段间严格依赖（后一阶段依赖
前一阶段全部节点），同阶段节点无依赖、可并行。execution_layers 输出
拓扑层，层内节点顺序确定（按注册顺序），可直接交给并行/串行执行器。
"""
from dataclasses import dataclass, field
from typing import Dict, List

from experts.registry import STAGE_ORDER


@dataclass
class Node:
    name: str
    stage: str
    depends_on: List[str] = field(default_factory=list)


@dataclass
class DAG:
    nodes: Dict[str, Node] = field(default_factory=dict)
    order: List[str] = field(default_factory=list)

    def layers(self) -> List[List[str]]:
        """拓扑分层：同层节点彼此独立，可并行。"""
        done: set = set()
        result: List[List[str]] = []
        remaining = list(self.order)
        while remaining:
            layer = [n for n in remaining
                     if all(d in done for d in self.nodes[n].depends_on)]
            if not layer:
                raise RuntimeError("DAG 存在环，无法分层")
            result.append(layer)
            done.update(layer)
            remaining = [n for n in remaining if n not in layer]
        return result


class Planner:
    def build_graph(self, experts, stage_order=None) -> DAG:
        """experts: 专家实例列表（含 name/stage）。"""
        stage_order = list(stage_order or STAGE_ORDER)
        by_stage: Dict[str, List[str]] = {s: [] for s in stage_order}
        extras: List[str] = []
        for expert in experts:
            if expert.stage in by_stage:
                by_stage[expert.stage].append(expert.name)
            else:
                extras.append(expert.name)

        dag = DAG()
        prev_nodes: List[str] = []
        for stage in stage_order:
            cur = list(by_stage[stage])
            for name in cur:
                dag.nodes[name] = Node(name=name, stage=stage,
                                       depends_on=list(prev_nodes))
                dag.order.append(name)
            if cur:
                prev_nodes = prev_nodes + cur
        for name in extras:  # 未归 stage 的节点挂在最后，依赖全部已知节点
            dag.nodes[name] = Node(name=name, stage="unknown",
                                   depends_on=list(prev_nodes))
            dag.order.append(name)
        return dag
