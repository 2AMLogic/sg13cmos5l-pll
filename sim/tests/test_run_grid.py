"""Ordering and artifact validation in the simulation grid runner."""

import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch, sentinel

from sim.harness import runner
from sim.harness.corners import DuplicateArtifactError, build_grid, resolve_corners


class RunGrid(unittest.TestCase):
    def setUp(self):
        self.points = build_grid(resolve_corners(["tt", "ff"]), [27], [3.3])
        self.first = runner.PointResult(self.points[0], "failed")
        self.second = runner.PointResult(self.points[1], "ok")

    def test_parallel_callbacks_can_finish_out_of_grid_order(self):
        callbacks = []
        second_reported = Event()

        def run_point(tb, pdk, point, workdir, **kwargs):
            if point == self.first.point:
                self.assertTrue(
                    second_reported.wait(timeout=5), "second callback timed out"
                )
                return self.first
            return self.second

        def on_result(result):
            callbacks.append(result)
            if result is self.second:
                second_reported.set()

        with patch.object(runner, "run_point", run_point):
            results = runner.run_grid(
                sentinel.tb,
                sentinel.pdk,
                self.points,
                Path("."),
                jobs=2,
                on_result=on_result,
            )
        self.assertEqual(callbacks, [self.second, self.first])
        self.assertEqual(results, [self.first, self.second])

    def test_serial_callbacks_and_results_follow_grid_order(self):
        expected = [self.first, self.second]
        callbacks = []
        with patch.object(runner, "run_point", side_effect=expected) as run_point:
            results = runner.run_grid(
                sentinel.tb,
                sentinel.pdk,
                self.points,
                Path("."),
                on_result=callbacks.append,
            )
        self.assertEqual(
            [call.args[2] for call in run_point.call_args_list], self.points
        )
        self.assertEqual(callbacks, expected)
        self.assertEqual(results, expected)

    def test_duplicate_artifact_id_is_rejected_before_launch(self):
        with patch.object(runner, "run_point") as run_point:
            with self.assertRaises(DuplicateArtifactError):
                runner.run_grid(
                    sentinel.tb, sentinel.pdk, self.points * 2, Path("."), jobs=2
                )
            run_point.assert_not_called()
