from unittest import TestCase

from scripts.contributions import search_route


class SnakeRouteTests(TestCase):
    def test_closed_route_resets_on_last_real_active_day(self):
        for active in (set(), {(52, 2)}, {(52, 1), (52, 2)},
                       {(0, 0), (6, 1), (30, 5), (50, 6), (52, 1), (52, 2)}):
            with self.subTest(active=active):
                route, seconds, eaten = search_route(53, active)
                self.assertEqual(route[0], route[-1])
                self.assertNotIn(route[0], route[1:-1])
                self.assertEqual(set(eaten), active)
                self.assertTrue(all(0 <= x < 53 and 0 <= y < 7 for x, y in route))
                self.assertTrue(all(abs(x-a) + abs(y-b) == 1 for (x,y),(a,b) in zip(route, route[1:])))
                if active:
                    self.assertEqual(max(eaten.values()), seconds[-1])

    def test_speed_increases_after_eating(self):
        route, seconds, eaten = search_route(53, {(52, 1), (52, 2)})
        i = route.index((52, 1))
        self.assertEqual(seconds[i], eaten[52, 1])
        self.assertLess(seconds[i+1] - seconds[i], seconds[i] - seconds[i-1])
