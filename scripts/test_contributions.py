from datetime import date
from unittest import TestCase

from scripts.contributions import merge_verified_days, search_route, wander
from random import Random


class SnakeRouteTests(TestCase):
    def test_random_walk_covers_grid_without_knowing_active_dates(self):
        grid = {(x, y) for x in range(53) for y in range(7)}
        first = list(wander((0, 3), 53, Random(10)))
        second = list(wander((0, 3), 53, Random(11)))
        self.assertNotEqual(first, second)
        self.assertEqual(set(first), grid)
        self.assertEqual(set(second), grid)

    def test_four_rounds_reset_on_real_active_days_and_close_the_route(self):
        active = {(0, 3), (30, 1), (52, 2)}
        route, seconds, visibility = search_route(53, active, seed=17)
        self.assertEqual(route[0], route[-1])
        self.assertTrue(all(abs(x-a) + abs(y-b) <= 1 for (x,y),(a,b) in zip(route, route[1:])))
        for cell, events in visibility.items():
            self.assertEqual([value for _, value in events], [0, 1]*4)
            for at, value in events:
                if value == 0:
                    self.assertEqual(route[seconds.index(at)], cell)

    def test_speed_increases_after_eating(self):
        active = {(0, 3), (30, 1), (52, 2)}
        route, seconds, visibility = search_route(53, active, seed=17)
        first_bite = min(events[0][0] for events in visibility.values())
        i = seconds.index(first_bite)
        self.assertLess(seconds[i+1] - seconds[i], seconds[i] - seconds[i-1])

    def test_verified_dates_are_merged_without_double_counting(self):
        a, b = date(2026, 7, 6), date(2026, 7, 7)
        days = [(a, 0, 0), (b, 4, 5)]
        verified = {a.isoformat(): [2, 1], b.isoformat(): [3, 2], "2025-01-01": [4, 8]}
        self.assertEqual(merge_verified_days(days, verified), [(a, 2, 1), (b, 4, 5)])
