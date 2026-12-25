from __future__ import annotations

import ast
import inspect
from collections.abc import Callable

import produce_html_performance_evidence as producer
from html_measurement_fixture_batch import BatchFixture
from html_production_collect_conditions import collect_conditions
from html_production_validate_plan import validate_plan


class PreflightOrderTest(BatchFixture):
    def test_producer_unconditionally_validates_all_planned_rows_before_worker_loop(self) -> None:
        def body_of(target: Callable[..., object]) -> list[ast.stmt]:
            tree = ast.parse(inspect.getsource(target))
            self.assertEqual(len(tree.body), 1)
            function = tree.body[0]
            if not isinstance(function, ast.FunctionDef):
                raise AssertionError("expected producer function")
            return function.body

        def calls(node: ast.AST, name: str) -> bool:
            return any(isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
                       and item.func.id == name for item in ast.walk(node))

        flow = body_of(producer.produce)

        def unconditional_step(name: str) -> int:
            indices = [i for i, node in enumerate(flow) if isinstance(node, ast.Assign)
                       and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)
                       and node.value.func.id == name]
            self.assertEqual(len(indices), 1)
            self.assertEqual(sum(calls(node, name) for node in flow), 1)
            return indices[0]

        plan_step = unconditional_step("validate_plan")
        worker_step = unconditional_step("collect_conditions")
        self.assertLess(plan_step, worker_step)
        plan = body_of(validate_plan)
        collect = body_of(collect_conditions)
        self.assertTrue(all(not calls(node, "_collect_condition_worker_pairs")
                            for node in [*flow[:worker_step], *plan]))
        assembly = [i for i, node in enumerate(plan)
                    if isinstance(node, ast.For) and isinstance(node.iter, ast.Name)
                    and node.iter.id == "all_measurement_rows"
                    and calls(node, "planned_expected")]
        validation = [i for i, node in enumerate(plan)
                      if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                      and isinstance(node.value.func, ast.Name)
                      and node.value.func.id == "_validate_planned_inputs"
                      and any(isinstance(arg, ast.Name) and arg.id == "planned_inputs"
                              for arg in node.value.args)]
        worker = [node for node in collect
                  if isinstance(node, ast.For) and isinstance(node.iter, ast.Name)
                  and node.iter.id == "measurement_rows" and calls(node, "_collect_condition_worker_pairs")]
        self.assertEqual(len(assembly), 1)
        self.assertEqual(len(validation), 1)
        self.assertEqual(len(worker), 1)
        self.assertLess(assembly[0], validation[0])
        row_loop = plan[assembly[0]]
        if not isinstance(row_loop, ast.For):
            raise AssertionError("expected planned row loop")
        self.assertFalse(any(isinstance(node, (ast.Break, ast.Continue, ast.Return))
                             for node in ast.walk(row_loop)))
        self.assertTrue(any(isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                            and isinstance(node.value.func, ast.Attribute)
                            and isinstance(node.value.func.value, ast.Name)
                            and node.value.func.value.id == "planned_inputs"
                            and node.value.func.attr == "append" for node in row_loop.body))
