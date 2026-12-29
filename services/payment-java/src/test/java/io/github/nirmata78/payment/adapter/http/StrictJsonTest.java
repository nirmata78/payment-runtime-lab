package io.github.nirmata78.payment.adapter.http;

import static java.nio.charset.StandardCharsets.ISO_8859_1;
import static java.nio.charset.StandardCharsets.UTF_16BE;
import static java.nio.charset.StandardCharsets.UTF_8;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.InstanceOfAssertFactories.STRING;

import io.github.nirmata78.payment.adapter.http.model.PaymentRequest;
import java.util.List;
import org.assertj.core.api.ThrowableAssert.ThrowingCallable;
import org.assertj.core.util.Throwables;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class StrictJsonTest {

    private static final String BODY = """
            {"merchant_id": 42, "amount_minor": 5000, "currency": "USD", "payment_token": "tok_ok"}""";

    private final StrictJson json = new StrictJson();

    @Test
    void readsACorrectBody() {
        assertThat(json.read(BODY.getBytes(UTF_8), PaymentRequest.class))
                .isEqualTo(new PaymentRequest(42, 5000, "USD", "tok_ok"));
    }

    @ParameterizedTest
    @ValueSource(
            strings = {"50.75", "5000.0", "5e3", "\"5000\"", "\"\"", "true", "null", "[5000]", "9223372036854775808"})
    void refusesAnAmountThatIsNotAnInteger(String amount) {
        assertThatThrownBy(reading(BODY.replace("5000", amount)))
                .isInstanceOf(MalformedRequestException.class)
                .hasMessage("amount_minor is missing or malformed.");
    }

    @ParameterizedTest
    @ValueSource(strings = {"4111111111111111", "4111.5", "true", "null", "[\"tok_ok\"]"})
    void refusesATokenThatIsNotAString(String token) {
        assertThatThrownBy(reading(BODY.replace("\"tok_ok\"", token)))
                .isInstanceOf(MalformedRequestException.class)
                .hasMessage("payment_token is missing or malformed.");
    }

    @ParameterizedTest
    @ValueSource(strings = {"merchant_id", "amount_minor", "currency", "payment_token"})
    void refusesAMissingField(String field) {
        assertThatThrownBy(reading(
                        BODY.replaceFirst("\"" + field + "\": [^,}]+,? ?", "").replace(", }", "}")))
                .isInstanceOf(MalformedRequestException.class)
                .hasMessage(field + " is missing or malformed.");
    }

    @Test
    void refusesAnUnknownField() {
        assertThatThrownBy(reading(BODY.replace("}", ", \"cvv\": \"123\"}")))
                .isInstanceOf(MalformedRequestException.class)
                .hasMessage("The body has an unknown field.");
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "null", "5", "[]", "\"\"", "{", "[" + BODY + "]", BODY + BODY, BODY + " x"})
    void refusesAnythingButOneJsonObject(String body) {
        assertThatThrownBy(reading(body))
                .isInstanceOf(MalformedRequestException.class)
                .hasMessage("The body must be one JSON object, with each field once.");
    }

    /** By default, Jackson would take the last amount of the first body, and blame our model for the second. */
    @Test
    void refusesARepeatedField() {
        String differentAmounts = BODY.replace("{", "{\"amount_minor\": 1, ");
        String equalAmounts = BODY.replace("}", ", \"amount_minor\": 5000}");

        for (String body : List.of(differentAmounts, equalAmounts)) {
            assertThatThrownBy(reading(body))
                    .isInstanceOf(MalformedRequestException.class)
                    .hasMessage("The body must be one JSON object, with each field once.");
        }
    }

    @Test
    void refusesEveryEncodingButUtf8() {
        assertThatThrownBy(() -> json.read(BODY.getBytes(UTF_16BE), PaymentRequest.class))
                .isInstanceOf(MalformedRequestException.class);
        assertThatThrownBy(() -> json.read(BODY.replace("tok_ok", "tök").getBytes(ISO_8859_1), PaymentRequest.class))
                .isInstanceOf(MalformedRequestException.class);
    }

    /** It could be a card number, and exceptions end up in logs (hard rule 14). */
    @ParameterizedTest
    @ValueSource(
            strings = {
                "{\"payment_token\": 4111111111111111}",
                "{\"amount_minor\": \"4111111111111111\"}",
                "{\"4111111111111111\": 1}",
                "{\"payment_token\": \"4111111111111111"
            })
    void neverRepeatsWhatWasSent(String body) {
        assertThatThrownBy(reading(body))
                .isInstanceOf(MalformedRequestException.class)
                .extracting(Throwables::getStackTrace, STRING)
                .doesNotContain("4111");
    }

    private ThrowingCallable reading(String body) {
        return () -> json.read(body.getBytes(UTF_8), PaymentRequest.class);
    }
}
