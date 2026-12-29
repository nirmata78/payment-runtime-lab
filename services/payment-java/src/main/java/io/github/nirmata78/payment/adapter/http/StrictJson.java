package io.github.nirmata78.payment.adapter.http;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.exc.UnrecognizedPropertyException;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;
import java.io.IOException;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;

/**
 * Reads and writes JSON the way the contract demands. Jackson's defaults would read {@code 50.75} as 50, {@code "5000"}
 * as 5000 and {@code null} as 0, without an error.
 */
public final class StrictJson {

    private static final String NOT_AN_OBJECT = "The body must be one JSON object, with each field once.";

    private static final DateTimeFormatter SIX_DECIMALS =
            new DateTimeFormatterBuilder().appendInstant(6).toFormatter();

    private final ObjectMapper mapper = JsonMapper.builder(JsonFactory.builder()
                    .disable(JsonFactory.Feature.CHARSET_DETECTION) // always UTF-8
                    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                    .build())
            .withCoercionConfigDefaults(neverConvert -> {
                for (var shape : CoercionInputShape.values()) {
                    neverConvert.setCoercion(shape, CoercionAction.Fail);
                }
            })
            .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
            // Also when the field is absent, because every field of a request is required.
            .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
            .defaultPropertyInclusion(
                    JsonInclude.Value.construct(JsonInclude.Include.NON_NULL, JsonInclude.Include.NON_NULL))
            .addModule(new SimpleModule().addSerializer(Instant.class, new TimestampSerializer()))
            .build();

    /**
     * Reads a request body. It takes the raw bytes, because in a {@code String} invalid UTF-8 has already been replaced.
     *
     * @throws MalformedRequestException if the body isn't exactly what the contract describes
     */
    public <T> T read(byte[] body, Class<T> type) {
        T value;
        try {
            value = mapper.readValue(body, type);
        } catch (IOException e) {
            throw new MalformedRequestException(whatIsWrong(e));
        }
        if (value == null) { // the body was the word null
            throw new MalformedRequestException(NOT_AN_OBJECT);
        }
        return value;
    }

    private static String whatIsWrong(IOException e) {
        if (e instanceof UnrecognizedPropertyException) {
            return "The body has an unknown field.";
        }
        if (e instanceof JsonMappingException mapping && !mapping.getPath().isEmpty()) {
            return mapping.getPath().getFirst().getFieldName() + " is missing or malformed.";
        }
        return NOT_AN_OBJECT;
    }

    /** Fields that don't apply are {@code null} in the model, and left out here. */
    public byte[] write(Object model) {
        try {
            return mapper.writeValueAsBytes(model);
        } catch (JsonProcessingException e) {
            throw new IllegalArgumentException(e);
        }
    }

    private static final class TimestampSerializer extends JsonSerializer<Instant> {
        @Override
        public void serialize(Instant timestamp, JsonGenerator json, SerializerProvider provider) throws IOException {
            json.writeString(SIX_DECIMALS.format(timestamp));
        }
    }
}
