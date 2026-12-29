package io.github.nirmata78.payment.adapter.http;

import static org.assertj.core.api.Assertions.assertThat;

import io.github.nirmata78.payment.adapter.http.model.PaymentRequest;
import io.javalin.config.RoutesConfig;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublishers;
import java.net.http.HttpResponse;
import java.net.http.HttpResponse.BodyHandlers;
import java.util.concurrent.CountDownLatch;
import java.util.function.Consumer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

class HttpServerTest {

    private final PrometheusMeterRegistry metrics = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
    private final HttpClient client = HttpClient.newHttpClient();
    private HttpServer server;

    @AfterEach
    void stop() {
        client.close();
        server.stop();
    }

    @Test
    void saysThatItIsHealthy() throws Exception {
        start(routes -> {});

        var answer = client.send(get("/healthz"), BodyHandlers.ofString());

        assertThat(answer.statusCode()).isEqualTo(200);
        assertThat(answer.body()).isEmpty();
    }

    @Test
    void showsItsMetricsToPrometheus() throws Exception {
        metrics.counter("payment.requests").increment(3);
        start(routes -> {});

        var answer = client.send(get("/metrics"), BodyHandlers.ofString());

        assertThat(answer.headers().firstValue("Content-Type")).hasValue("text/plain; version=0.0.4; charset=utf-8");
        assertThat(answer.body()).contains("\npayment_requests_total 3.0\n");
    }

    @Test
    void runsEveryRequestOnAVirtualThread() throws Exception {
        start(routes -> routes.get(
                "/thread",
                ctx -> ctx.result("virtual: " + Thread.currentThread().isVirtual())));

        assertThat(client.send(get("/thread"), BodyHandlers.ofString()).body()).isEqualTo("virtual: true");
    }

    @Test
    void finishesTheRunningRequestsBeforeItStops() throws Exception {
        var running = new CountDownLatch(1);
        start(routes -> routes.get("/slow", ctx -> {
            running.countDown();
            Thread.sleep(500);
            ctx.result("done");
        }));

        var answer = client.sendAsync(get("/slow"), BodyHandlers.ofString());
        running.await();
        server.stop();

        assertThat(answer.get().body()).isEqualTo("done");
    }

    /** Jackson is on the class path, so without our setting Javalin would find it and use its loose defaults. */
    @Test
    void doesNotReadBodiesWithJavalinsOwnJson() throws Exception {
        start(routes -> routes.post(
                "/body",
                ctx -> ctx.result(
                        "read " + ctx.bodyAsClass(PaymentRequest.class).amountMinor())));

        var request = HttpRequest.newBuilder(uri("/body"))
                .POST(BodyPublishers.ofString("""
                        {"merchant_id": 42, "amount_minor": 50.75, "currency": "USD", "payment_token": "tok_ok"}"""))
                .build();
        HttpResponse<String> answer = client.send(request, BodyHandlers.ofString());

        assertThat(answer.statusCode()).isEqualTo(500);
        assertThat(answer.body()).doesNotContain("read");
    }

    private void start(Consumer<RoutesConfig> api) {
        server = new HttpServer(metrics, api);
        server.start("127.0.0.1", 0);
    }

    private HttpRequest get(String path) {
        return HttpRequest.newBuilder(uri(path)).build();
    }

    private URI uri(String path) {
        return URI.create("http://127.0.0.1:" + server.port() + path);
    }
}
