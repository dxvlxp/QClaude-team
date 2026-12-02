# City scenarios

Run `python -B server.py` from the repository root and open `http://localhost:8765/`. Select a city at the top of the left panel and a preset in **City scenario** at the bottom. Press **Play** to start a new preset. **Default city demo** returns to the original city plan.

The Kazan concert preset ends with all 160 scooters at Kazan Arena. The other presets model a rainy morning with a timed road closure, a morning commute, an afternoon at the park, a campus morning and a snowy school morning.

The city picker reads ready-to-play data from `mockup/cities/scenarios/`. To edit the presets or rebuild after updating the city data, update `mockup/build_scenarios.py` and run `python -B -m mockup.build_scenarios`. The builder runs the planner and validates the resulting delivery plan before saving it. It uses a bidirectional approximation of the cached city roads. Playback follows the computed plan, including timed closures.
