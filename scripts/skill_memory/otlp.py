"""Explicit OTLP/HTTP protobuf export of a selected local telemetry batch."""

from collections import Counter
from ipaddress import ip_address
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from . import TOKEN_FIELDS, __version__


def attributes(target, **values):
    for name, value in values.items():
        if value is not None:
            target.add(key=name).value.string_value = str(value)


def signals(skill_id, runs):
    from opentelemetry.proto.collector.logs.v1 import logs_service_pb2
    from opentelemetry.proto.collector.metrics.v1 import metrics_service_pb2
    from opentelemetry.proto.collector.trace.v1 import trace_service_pb2

    traces = trace_service_pb2.ExportTraceServiceRequest()
    logs = logs_service_pb2.ExportLogsServiceRequest()
    metrics = metrics_service_pb2.ExportMetricsServiceRequest()
    trace_resource = traces.resource_spans.add()
    log_resource = logs.resource_logs.add()
    metric_resource = metrics.resource_metrics.add()
    for resource in (trace_resource, log_resource, metric_resource):
        attributes(resource.resource.attributes, **{"service.name": skill_id})
    trace_scope = trace_resource.scope_spans.add()
    log_scope = log_resource.scope_logs.add()
    metric_scope = metric_resource.scope_metrics.add()
    for scope in (trace_scope, log_scope, metric_scope):
        scope.scope.name = "skill-memory"
        scope.scope.version = __version__

    for run in runs:
        trace_id = bytes.fromhex(run["run_id"])
        span_id = trace_id[:8]
        span = trace_scope.spans.add(
            trace_id=trace_id, span_id=span_id, name="skill.run", kind=1,
            start_time_unix_nano=run["started_ns"], end_time_unix_nano=run["ended_ns"],
        )
        span.status.code = (1 if run["outcome"] == "ok" else
                            2 if run["error_code"] is not None else 0)
        dimensions = {"skill.version": run["skill_version"], "skill.outcome": run["outcome"],
                      "error.type": run["error_code"], "skill.recovery": run["recovery"],
                      "skill.lesson.id": run["lesson_id"]}
        attributes(span.attributes, **dimensions)
        if run["error_code"]:
            log = log_scope.log_records.add(
                time_unix_nano=run["ended_ns"], trace_id=trace_id, span_id=span_id,
                severity_number=13 if run["outcome"] == "ok" else 17,
                severity_text="WARN" if run["outcome"] == "ok" else "ERROR",
            )
            log.body.string_value = run["error_message"]
            attributes(log.attributes, **dimensions)

    start = min(run["started_ns"] for run in runs)
    end = max(run["ended_ns"] for run in runs)

    def counter(name, unit, counts, dimension=None):
        metric = metric_scope.metrics.add(name="skill_memory." + name, unit=unit)
        metric.sum.aggregation_temporality = 1  # Delta.
        metric.sum.is_monotonic = True
        for label, count in sorted(counts.items()):
            point = metric.sum.data_points.add(
                start_time_unix_nano=start, time_unix_nano=end, as_int=count,
            )
            if dimension:
                attributes(point.attributes, **{dimension: label})

    counter("runs", "{run}", Counter(run["outcome"] for run in runs), "skill.outcome")
    errors = Counter(run["error_code"] for run in runs if run["error_code"])
    if errors:
        counter("errors", "{error}", errors, "error.type")
    recoveries = Counter(run["recovery"] for run in runs if run["recovery"])
    if recoveries:
        counter("recoveries", "{attempt}", recoveries, "skill.recovery")
    counter("dispatches", "{attempt}", {"total": sum(run["dispatches"] for run in runs)})
    counter("unknown_usage", "{attempt}", {"total": sum(run["unknown_attempts"] for run in runs)})
    tokens = {
        key: sum(run["tokens"][key] for run in runs if run["tokens"][key] is not None)
        for key in TOKEN_FIELDS if any(run["tokens"][key] is not None for run in runs)
    }
    if tokens:
        counter("known_tokens", "{token}", tokens, "skill.token.type")

    durations = [run["duration_ms"] for run in runs]
    bounds = (10, 50, 100, 250, 500, 1000, 5000, 30000)
    buckets = [0] * (len(bounds) + 1)
    for duration in durations:
        buckets[sum(bound < duration for bound in bounds)] += 1
    metric = metric_scope.metrics.add(name="skill_memory.run.duration", unit="ms")
    metric.histogram.aggregation_temporality = 1
    metric.histogram.data_points.add(
        start_time_unix_nano=start, time_unix_nano=end, count=len(runs), sum=sum(durations),
        explicit_bounds=bounds, bucket_counts=buckets,
    )
    yield "traces", traces, trace_service_pb2.ExportTraceServiceResponse
    yield "metrics", metrics, metrics_service_pb2.ExportMetricsServiceResponse
    if log_scope.log_records:
        yield "logs", logs, logs_service_pb2.ExportLogsServiceResponse


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def export(endpoint, skill_id, runs):
    from google.protobuf.message import DecodeError

    if not runs:
        return []
    parsed = urlsplit(endpoint)
    if (not parsed.hostname or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment):
        raise ValueError("Supply an OTLP base endpoint without credentials, query, or fragment.")
    if parsed.scheme != "https":
        loopback = parsed.hostname == "localhost"
        try:
            loopback = loopback or ip_address(parsed.hostname).is_loopback
        except ValueError:
            pass
        if parsed.scheme != "http" or not loopback:
            raise ValueError("Use HTTPS for OTLP, or HTTP for a loopback receiver.")
    client = build_opener(ProxyHandler({}), NoRedirect())
    sent = []
    for signal, payload, response_type in signals(skill_id, runs):
        req = Request(f"{endpoint.rstrip('/')}/v1/{signal}", data=payload.SerializeToString(),
                      headers={"Content-Type": "application/x-protobuf"}, method="POST")
        try:
            with client.open(req, timeout=3) as response:
                body = response.read(65537)
        except (HTTPError, URLError, OSError) as exc:
            raise ValueError(f"OTLP {signal} request failed. Accepted signals: {', '.join(sent) or 'none'}.") from exc
        parsed_response = response_type()
        try:
            if len(body) > 65536:
                raise ValueError("OTLP response exceeds 64 KiB.")
            parsed_response.ParseFromString(body)
        except (ValueError, TypeError, DecodeError) as exc:
            raise ValueError(f"Invalid OTLP {signal} response. Accepted signals: {', '.join(sent) or 'none'}.") from exc
        if (parsed_response.HasField("partial_success") and
                any(field.name.startswith("rejected_") and value
                    for field, value in parsed_response.partial_success.ListFields())):
            raise ValueError(f"OTLP receiver rejected some {signal}. Accepted signals: {', '.join(sent) or 'none'}.")
        sent.append(signal)
    return sent
