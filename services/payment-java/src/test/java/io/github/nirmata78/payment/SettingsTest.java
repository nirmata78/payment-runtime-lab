package io.github.nirmata78.payment;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Map;
import org.junit.jupiter.api.Test;

class SettingsTest {

    /** Callers aren't authenticated in v1, so other machines must not reach the service unless someone asks for it. */
    @Test
    void listensOnThisMachineOnlyByDefault() {
        assertThat(Settings.from(Map.of())).isEqualTo(new Settings("127.0.0.1", 8082));
    }

    @Test
    void readsTheEnvironment() {
        assertThat(Settings.from(Map.of("HTTP_HOST", "0.0.0.0", "HTTP_PORT", "9000")))
                .isEqualTo(new Settings("0.0.0.0", 9000));
    }

    @Test
    void namesTheSettingThatIsWrong() {
        assertThatThrownBy(() -> Settings.from(Map.of("HTTP_PORT", "http")))
                .hasMessageContaining("HTTP_PORT is \"http\"");
    }
}
