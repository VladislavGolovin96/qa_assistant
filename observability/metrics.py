

from prometheus_client import Counter, Histogram, Gauge, start_http_server


pipeline_requests = Counter(
    "qa_pipeline_requests_total",
    "Total pipeline requests",
    ["source_type", "status"],
)

pipeline_duration = Histogram(
    "qa_pipeline_duration_seconds",
    "Pipeline end-to-end duration",
    buckets=[5, 10, 20, 30, 45, 60, 90, 120],
)

critic_score_gauge = Gauge(
    "qa_critic_score",
    "Last critic quality score",
)

iteration_count = Histogram(
    "qa_iteration_count",
    "Number of Critic→TestGen iterations",
    buckets=[1, 2],
)


def start_metrics_server(port: int = 8001):
    start_http_server(port)