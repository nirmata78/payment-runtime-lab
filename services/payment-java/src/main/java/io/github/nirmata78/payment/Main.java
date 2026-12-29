package io.github.nirmata78.payment;

import io.github.nirmata78.payment.adapter.http.HttpServer;
import io.micrometer.core.instrument.binder.jvm.JvmGcMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.system.ProcessorMetrics;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;

/** Starts the service. Every object is created here and handed to the constructors that need it. */
public final class Main {

    private Main() {}

    public static void main(String[] args) {
        var settings = Settings.from(System.getenv());

        var metrics = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
        new JvmMemoryMetrics().bindTo(metrics);
        new JvmGcMetrics().bindTo(metrics);
        new ProcessorMetrics().bindTo(metrics);

        var server = new HttpServer(metrics, routes -> {});
        server.start(settings.httpHost(), settings.httpPort());
        Runtime.getRuntime().addShutdownHook(new Thread(server::stop));
    }
}
