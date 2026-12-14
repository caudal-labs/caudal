package io.caudal.server;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.within;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class CaudalPropertiesTest {

    private static CaudalProperties props(double decayPerBucket, Duration halfLife) {
        return new CaudalProperties(30, 0, 0, 0, decayPerBucket, halfLife, 0, 0, 0, 0, 0, null, null);
    }

    @Test
    void halfLife_winsOverDecayPerBucket() {
        assertThat(props(0.0253, Duration.ofMinutes(2)).effectiveDecayPerBucket()).isCloseTo(0.1591, within(1e-4));
    }

    @Test
    void withoutHalfLife_decayPerBucketIsUsed() {
        assertThat(props(0.05, null).effectiveDecayPerBucket()).isEqualTo(0.05);
        assertThat(props(0, null).effectiveDecayPerBucket()).isEqualTo(0.0253);
    }

    @Test
    void halfLife_mustBePositive() {
        assertThatThrownBy(() -> props(0, Duration.ZERO)).isInstanceOf(IllegalArgumentException.class);
    }
}
