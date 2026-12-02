# Intro to AI Hackathon — Electric Scooter Rebalancing

Before the next time period begins, the operator needs to move scooters to the zones where they will be needed. Each team must develop a working prototype that assigns transportation jobs to vans, plans their routes, and updates those routes when a road closes. See [the original assignment, slides 15–25](Week%2014%20Lecture%20Slides.pdf).

## What are we modeling?

- Represent the city as a simplified graph. Each road needs a traffic-aware travel time and a length for calculating total distance.
- The city has 150–200 scooters and 2–5 initially empty vans. Each van holds up to 10 scooters.
- Demand changes throughout a weekday. In the morning (07:00–10:00), people travel from residential areas to transit hubs and universities. During the day (10:00–17:00), demand shifts toward the city center, offices, and leisure areas. In the evening (17:00–22:00), people return home or travel for leisure. At night (22:00–07:00), demand is lowest and the fleet prepares for the morning.
- An average rental lasts 10–12 minutes. A battery charge supports 20–50 km or 40–75 minutes of riding. Charging is automatic. Individual pedestrians and cars, weather, breakdowns, and van refueling may be omitted.

## What should a prototype do?

1. Determine for each zone the surplus or shortage of scooters for the next period. Assign stops to vans and the number of scooters to load or unload. The plan must correct all imbalances on time, respect capacity at each site, and minimize total distance.
2. For each van, select the order of visiting zones and the path along the roads between adjacent stops, taking into account traffic jams.
3. While driving, simulate a road closure due to repairs or an accident and quickly recalculate the remaining route.

Use algorithms from the Intro to AI course as the basis of the solution. Any technology stack, libraries, and LLMs are allowed. Every participant must understand the overall approach and be able to explain their contribution.

## What to show on tests

All teams use a common benchmark. For each scenario, we need a distribution of zones between vans and a route sheet for each van with the order of stops, routes and travel times. Display two metrics separately:

- **Makespan** — the time when the last van finishes its work.
- **Total distance** — sum of distances traveled by all vans.

Include the results in the presentation. During the presentation, demonstrate the running simulation, including a road closure during a trip and the updated route.

## Deliverables and deadlines

| Deadline | What is required |
|---|---|
| 2 December 2026, by 19:00 | Add the team name and every member's IU email to the shared PDF of teams for Telegram. Teams have five members from any groups; smaller teams are allowed only if no additional members are available. Missing the list deadline counts as declining participation. There is no retake. |
| 3 December 2026, by 08:50 | One member uploads `TeamName.pdf` to Moodle. Include a link to the source code **on GitLab**. Keep the repository private before the deadline and make it public afterward. |
| 3 December 2026, from 11:00 | In-person presentations: up to 10 minutes to present and 5 minutes for questions. All members must attend unless excused by DoE. Presentation order and rooms will be announced by 10:30. |

In the presentation, indicate the responsibilities and actual contributions of each person, including any lack of participation, if any. Explain the algorithms, show benchmark results, strengths and weaknesses of the solution, and plans for improvement. If you used additional functionality of another team, indicate it on a separate slide.

## Grading

The hackathon contributes 10% of the course grade: 3% for the benchmark demonstration, 2% for explaining the approach and algorithms, 2% for individual contribution, and 1% each for presentation quality, analysis of strengths and weaknesses, and improvement plans. An additional 1% bonus is available for relevant extra functionality. One team develops the shared benchmark and receives a bonus point for that contribution.
