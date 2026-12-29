package io.github.nirmata78.payment.adapter.http;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;
import io.github.nirmata78.payment.adapter.http.model.PaymentRequest;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.stream.Stream;
import org.junit.jupiter.api.Named;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.yaml.snakeyaml.Yaml;

/** The models are generated with our own template, so the result is checked against the contract's examples. */
class ContractModelsTest {

    /** Reads the examples of answers too, where a field may be absent. StrictJson is for requests only. */
    private static final ObjectMapper LOOSE = JsonMapper.builder()
            .addModule(new SimpleModule().addDeserializer(Instant.class, new JsonDeserializer<>() {
                @Override
                public Instant deserialize(JsonParser json, DeserializationContext context) throws IOException {
                    return Instant.parse(json.getText());
                }
            }))
            .build();

    private final StrictJson json = new StrictJson();

    @ParameterizedTest(name = "{0} {1}")
    @MethodSource
    void readsEveryRequest(Class<?> model, String name, JsonNode example) throws Exception {
        assertThat(json.read(LOOSE.writeValueAsBytes(example), model)).isEqualTo(LOOSE.treeToValue(example, model));
    }

    static Stream<Arguments> readsEveryRequest() throws Exception {
        return examples("/paths", "requestBody");
    }

    @ParameterizedTest(name = "{0} {1}")
    @MethodSource
    void writesEveryExampleAsItIs(Class<?> model, String name, JsonNode example) throws Exception {
        assertThat(LOOSE.readTree(json.write(LOOSE.treeToValue(example, model))))
                .isEqualTo(example);
    }

    static Stream<Arguments> writesEveryExampleAsItIs() throws Exception {
        return examples("", "content");
    }

    /** Every example below a field with this name, with the model of its schema. */
    private static Stream<Arguments> examples(String part, String field) throws Exception {
        JsonNode contract = LOOSE.valueToTree(new Yaml().load(Files.readString(Path.of("../../api/v1/openapi.yaml"))));
        var examples = new ArrayList<Arguments>();
        for (JsonNode found : contract.at(part).findValues(field)) {
            for (JsonNode body : found.findParents("examples")) {
                String schema = body.at("/schema/$ref").textValue();
                Class<?> model = Class.forName(PaymentRequest.class.getPackageName()
                        + schema.substring(schema.lastIndexOf('/')).replace('/', '.'));
                for (var example : body.get("examples").properties()) {
                    JsonNode reference = example.getValue().path("$ref");
                    JsonNode target = reference.isTextual()
                            ? contract.at(reference.textValue().substring(1))
                            : example.getValue();
                    examples.add(Arguments.of(
                            Named.of(model.getSimpleName(), model), example.getKey(), target.get("value")));
                }
            }
        }
        return examples.stream();
    }

    /** A request that reaches a log must not show its token (hard rule 14). */
    @Test
    void doesNotShowTheTokenAsText() {
        assertThat(new PaymentRequest(42, 5000, "USD", "tok_ok")).hasToString("PaymentRequest");
    }
}
