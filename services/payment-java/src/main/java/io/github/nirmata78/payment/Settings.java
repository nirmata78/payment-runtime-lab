package io.github.nirmata78.payment;

import java.util.Map;

/** What can be changed from outside. It is read from the environment once, at the start. */
record Settings(String httpHost, int httpPort) {

    static Settings from(Map<String, String> environment) {
        return new Settings(
                environment.getOrDefault("HTTP_HOST", "127.0.0.1"),
                port(environment.getOrDefault("HTTP_PORT", "8082")));
    }

    private static int port(String value) {
        try {
            return Integer.parseInt(value);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("HTTP_PORT is \"" + value + "\", want a port such as 8082", e);
        }
    }
}
