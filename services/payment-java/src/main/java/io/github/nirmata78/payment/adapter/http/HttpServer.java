package io.github.nirmata78.payment.adapter.http;

import io.javalin.Javalin;
import io.javalin.config.RoutesConfig;
import io.javalin.json.JsonMapper;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import java.time.Duration;
import java.util.function.Consumer;

/** The HTTP server. Every request runs on its own virtual thread, so a handler may simply wait. */
public final class HttpServer {

    /** Longer than the 2,000 ms that a request may take, and shorter than the 10 s after which Docker kills us. */
    private static final Duration TIME_TO_FINISH = Duration.ofSeconds(5);

    private final Javalin javalin;

    /** Sets the server up, with the routes that {@code api} adds. */
    public HttpServer(PrometheusMeterRegistry metrics, Consumer<RoutesConfig> api) {
        javalin = Javalin.create(config -> {
            config.concurrency.useVirtualThreads = true;
            // Without this, stop() cuts off the requests that are still running.
            config.jetty.modifyServer(server -> server.setStopTimeout(TIME_TO_FINISH.toMillis()));
            // Turns off ctx.bodyAsClass(), which would read 50.75 as 50. Handlers use StrictJson.
            config.jsonMapper(new JsonMapper() {});
            config.startup.showJavalinBanner = false;
            // Its thread would keep the process alive for 5 s when the port is taken.
            config.startup.startupWatcherEnabled = false;

            config.routes.get("/healthz", ctx -> {});
            config.routes.get(
                    "/metrics",
                    ctx -> ctx.contentType("text/plain; version=0.0.4; charset=utf-8")
                            .result(metrics.scrape()));
            api.accept(config.routes);
        });
    }

    /** Starts to accept requests. Port 0 means any free one. */
    public void start(String host, int port) {
        javalin.start(host, port);
    }

    public int port() {
        return javalin.port();
    }

    /** Refuses new connections, and waits for the requests that are still running. */
    public void stop() {
        javalin.stop();
    }
}
