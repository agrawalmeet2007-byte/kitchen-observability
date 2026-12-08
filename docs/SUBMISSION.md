# Observability Stack for Food & Beverage

## Completion note

I built a dashboard for 12 simulated cloud kitchens. It shows which outlets are seeing failed or slow orders and links each alert to a request ID in the JSON logs. In the demo, Mumbai had three failed orders and Hyderabad had slow responses even though its orders succeeded. All 18 automated tests passed, and I verified the dashboard and API in a temporary Docker deployment. I also documented both alert rules, the rollback steps and what I would change before a live rollout.

## Submission links

- [Public GitHub repository](https://github.com/agrawalmeet2007-byte/kitchen-observability)
- [Docker deployment proof](https://github.com/agrawalmeet2007-byte/kitchen-observability/blob/main/docs/docker-check.txt)
- [Five-minute captioned video](https://github.com/agrawalmeet2007-byte/kitchen-observability/releases/download/kitchen-demo-v1/kitchen-watch.mp4)
- [Retrospective](https://github.com/agrawalmeet2007-byte/kitchen-observability/blob/main/docs/RETROSPECTIVE.md)
- [Test and deployment screenshot](https://github.com/agrawalmeet2007-byte/kitchen-observability/blob/main/docs/passing-tests.png)
- [Dashboard screenshot](https://github.com/agrawalmeet2007-byte/kitchen-observability/releases/download/kitchen-demo-v1/dashboard.png)
- [Project review PDF](https://github.com/agrawalmeet2007-byte/kitchen-observability/blob/main/docs/project-review.pdf)
